import random
import requests
import time
import json
import os
from collections import Counter, defaultdict

BASE_CACHE_PATH = "cache/"

class ControlledGraphReader:
    def __init__(self):
        self.profiles = {}
        self.profileToFriends  = {}

        self.controlledProfilesFile = "controlledGraph/profiles.json"
        self.controlledFriendsFile = "controlledGraph/friends.json"
    
    def _loadCaches(self):
        if os.path.exists(self.controlledProfilesFile):
            with open(self.controlledProfilesFile, "r") as f:
                self.profiles = json.load(f)
            
        if os.path.exists(self.controlledFriendsFile):
            with open(self.controlledFriendsFile, "r") as f:
                self.profileToFriends = json.load(f)

    def start(self):
        self._loadCaches()

    def getProfile(self, profileIndex):
        return self.profiles[profileIndex]
    
    def getProfileFriends(self, profileIndex):
        return self.profileToFriends[profileIndex]
        

class SteamCrawler:
    def __init__(self, apiKey, baseId, controlled = False):
        # Configurações básicas do programa
        self.apiKey  = apiKey
        self.baseUrl = "http://api.steampowered.com/ISteamUser"
        self.currId  = baseId
        self.baseId  = baseId
        self.totalApiRequests = 0
        self.recentPath = []

        # Define se vai chamar a API ou usar um grafo controlado
        self.useApi = not controlled
        self.controllegGraph = ControlledGraphReader()
        self.controllegGraph.start()
        
        # Caches
        self.profiles = {}
        self.profileToFriends = {}
        self.nationalityMatrix = defaultdict(Counter)

        # Caminhos para arquivos
        self.profilesFile      = BASE_CACHE_PATH + "profiles.json"
        self.friendsFile       = BASE_CACHE_PATH + "friends.json"
        self.nationalitiesFile = BASE_CACHE_PATH + "nationalities.json"
        self.currIdFile        = BASE_CACHE_PATH + "currId.txt"

    def _loadCaches(self):
        if os.path.exists(self.profilesFile):
            with open(self.profilesFile, "r") as f:
                self.profiles = json.load(f)
            
        if os.path.exists(self.friendsFile):
            with open(self.friendsFile, "r") as f:
                self.profileToFriends = json.load(f)
            
        if os.path.exists(self.nationalitiesFile):
            with open(self.nationalitiesFile, "r") as f:
                matrix = json.load(f)
                self.nationalityMatrix = defaultdict(Counter, {k: Counter(v) for k, v in matrix.items()})

        if os.path.exists(self.currIdFile):
            with open(self.currIdFile, "r") as f:
                self.currId = f.readline().strip()

    def _saveCaches(self):
        with open(self.profilesFile, "w") as f:
            json.dump(self.profiles, f, indent=4, ensure_ascii=False)
        
        with open(self.friendsFile, "w") as f:
            json.dump(self.profileToFriends, f, indent=4, ensure_ascii=False)
            
        with open(self.nationalitiesFile, "w") as f:
            # Convert defaultdict(Counter) to a normal nested dict so JSON can serialize it natively
            matrix = {k: dict(v) for k, v in self.nationalityMatrix.items()}
            json.dump(matrix, f, indent=4, ensure_ascii=False)

        with open(self.currIdFile, "w") as f:
            f.write(self.currId)
    
    def _fakeApiCall(self, url, params):
        isFriendsRequest = "GetFriendList" in url
        paramsIdsKey = "steamid" if isFriendsRequest else "steamids"
        indexes = params[paramsIdsKey].split(',')

        if (isFriendsRequest):
            index = indexes[0]
            friendsIds = self.controllegGraph.getProfileFriends(index)
            friends = [{'steamid': id} for id in friendsIds]
            return {'friendslist': {'friends': friends}}
        else:
            players = []
            for i in indexes:
                player = self.controllegGraph.getProfile(i)
                players.append({ 
                    'steamid': player["id"],
                    'loccountrycode': player["country"],
                    'communityvisibilitystate': 3
                })
            return {'response': {'players': players}}
            

    def _apiCall(self, url, params, level = 1):
        if not self.useApi: return self._fakeApiCall(url, params)

        if (level >= 5):
            print("Recursing a lot!")

        if (self.totalApiRequests >= 95_000):
            raise RuntimeError("TOTAL_API_REQS_BIG_ENOUGH")

        try:
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 429:
                # Requests sent too fast. Sleeping 60s...
                time.sleep(60)
                return self._apiCall(url, params, level+1)
                
            elif response.status_code == 403:
                # Daily limit of 100,000 API calls reached or invalid key.
                raise RuntimeError("API_QUOTA_EXHAUSTED")
                
            elif response.status_code != 200:
                return None
            
            self.totalApiRequests += 1
            return response.json()
        except requests.exceptions.RequestException:
            # Connection stuttered. Retrying in 5 seconds...
            time.sleep(5)
            return self._apiCall(url, params, level+1)

    def getProfileData(self, steamId : str):
        if steamId in self.profiles and steamId in self.profileToFriends:
            if self.profiles[steamId]["friendCount"] is not None:
                return self.profiles[steamId], self.profileToFriends[steamId]
            
        if steamId not in self.profiles or self.profiles[steamId]["friendCount"] is None:
            url = f"{self.baseUrl}/GetPlayerSummaries/v0002/"
            params = {'key': self.apiKey, 'steamids': steamId}
            
            res = self._apiCall(url, params)
            players = res.get('response', {}).get('players', []) if res else []
            
            if players:
                player = players[0]
                self.profiles[steamId] = {
                    "country": player.get('loccountrycode'),
                    "isPublic": player.get('communityvisibilitystate') == 3,
                    "friendCount": None
                }
            else:
                self.profiles[steamId] = {"country": None, "isPublic": False, "friendCount": 0}

        if self.profiles[steamId]["isPublic"]:
            if steamId not in self.profileToFriends:
                url = f"{self.baseUrl}/GetFriendList/v0001/"
                params = {'key': self.apiKey, 'steamid': steamId, 'relationship': 'friend'}
                
                res = self._apiCall(url, params)

                if res is None: #Friends list not public although it is a public profile
                    self.profileToFriends[steamId] = []
                    self.profiles[steamId]["friendCount"] = 0
                else:    
                    friends = res.get('friendslist', {}).get('friends', []) if res else []
                    friendIds = [f['steamid'] for f in friends]
                    
                    self.profileToFriends[steamId] = friendIds
                    self.profiles[steamId]["friendCount"] = len(friendIds)
        else:
            # Private profiles have 0 friends visible to the API
            self.profileToFriends[steamId] = []
            self.profiles[steamId]["friendCount"] = 0

        if self.profiles[steamId]["friendCount"] is None:
            self.profiles[steamId]["friendCount"] = 0

        return self.profiles[steamId], self.profileToFriends[steamId]
    
    def getFriendsData(self, friendIds : list[str]):
        uncachedIds = [uid for uid in friendIds if uid not in self.profiles]
        if not uncachedIds:
            return

        for i in range(0, len(uncachedIds), 100):
            batch = uncachedIds[i:i+100]
            url = f"{self.baseUrl}/GetPlayerSummaries/v0002/"
            params = {'key': self.apiKey, 'steamids': ','.join(batch)}
            res = self._apiCall(url, params)
            
            players = res.get('response', {}).get('players', [])
            foundIds = set()
            for player in players:
                fid = player.get('steamid')
                self.profiles[fid] = {
                    "country": player.get('loccountrycode'),
                    "isPublic": player.get('communityvisibilitystate') == 3,
                    "friendCount": None 
                }
                foundIds.add(fid)
            for fid in batch:
                if fid not in foundIds:
                    self.profiles[fid] = {"country": None, "isPublic": False, "friendCount": None}
            time.sleep(0.1)
    
    def crawl(self, burnInSteps : int, maxSteps: int):
        self._loadCaches()

        try:
            acceptedSteps = 0
            previousId = self.currId
            
            profile, friends = self.getProfileData(self.currId)
            self.getFriendsData(friends)
            
            while True:
                country = profile["country"]
                degree = profile["friendCount"]

                if not profile["isPublic"] or degree == 0:
                    print(f"Anchor node {self.currId} became invalid. Resetting back to previous: {previousId}")
                    self.currId = previousId if previousId != self.currId else self.baseId
                    
                    profile, friends = self.getProfileData(self.currId)
                    self.getFriendsData(friends)
                    
                    time.sleep(1) 
                    continue    
                    
                nextId = random.choice(friends)
                nextProfile, nextProfileFriends = self.getProfileData(nextId)
                friendsDegree = nextProfile["friendCount"]
                
                accepted = False

                if degree == 1: # Skipping randomness if I can only go to one node
                    accepted = True
                elif nextProfile["isPublic"] and friendsDegree > 0:
                    if random.random() < min(1.0, degree / friendsDegree):
                        accepted = True
                        
                if accepted:    
                    acceptedSteps += 1

                    if acceptedSteps >= burnInSteps and country:
                        for friendId in friends:
                            friendCountry = self.profiles.get(friendId, {}).get("country")
                            if friendCountry:
                                self.nationalityMatrix[country][friendCountry] += 1

                    self.currId = nextId
                    previousId = self.currId
                    profile = nextProfile
                    friends = nextProfileFriends
                    self.getFriendsData(friends)

                    if acceptedSteps >= maxSteps:
                        break

                    # Avoid getting stuck for whatever reason
                    self.recentPath.append(nextId)
                    if len(self.recentPath) > 20:
                        self.recentPath.pop(0)

                    if len(self.recentPath) == 20 and len(set(self.recentPath)) < 4:
                        print(f"Loop fechado detectado, forçando reinicio.")
                        self.currId = self.baseId
                        profile, friends = self.getProfileData(self.currId)
                        self.getFriendsData(friends)
                        self.recentPath.clear()
                        time.sleep(1)
                        continue

                    print(f"Accepted transition to {nextId}")
                else:
                    print(f"Rejected transition. Staying.")
                    
                if self.useApi: time.sleep(0.2)
        except RuntimeError as e:
            if str(e) == "API_QUOTA_EXHAUSTED":
                print(f"Crawl ended early due to Steam blocking after {self.totalApiRequests} requests.")
            elif str(e) == "TOTAL_API_REQS_BIG_ENOUGH":
                print(f"Crawl ended early due to making {self.totalApiRequests} requests.")
        except KeyboardInterrupt:
            print(f"Execution interrupted by user afeter {self.totalApiRequests} requests. Saving progress before exiting...")
        except Exception:
            print(f"Something went wrong, shutting down after {self.totalApiRequests} requests")
        finally:
            # 📌 CRITICAL: Always push progress arrays to local JSON structures on termination!
            self._saveCaches()    

myApiKey = "92E335994830AF34BC62DBC79361A38F"
myBaseId = "1"
crawler = SteamCrawler(myApiKey, myBaseId, controlled=True)

if __name__ == "__main__":
    crawler.crawl(burnInSteps=100, maxSteps=250)