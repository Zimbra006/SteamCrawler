import json
import random

class ControlledGraphCreator:
    def __init__(self, maxProfiles = 1_000_000):
        self.maxProfiles = maxProfiles
        
        # Graphs
        self.profiles = {}
        self.profileToFriends = {}

        # Caminhos para arquivos
        self.profilesFile = "controlledGraph/profiles.json"
        self.friendsFile  = "controlledGraph/friends.json"

        self.possibleNationalities = {
            0.4: "BR",
            0.2: "US",
            0.15: "RU",
            0.15: "EG",
            0.1: "KR"
        }

    def getRandomNumberOfFriends(self, maxFriends = 100):
        return random.binomialvariate(maxFriends, 0.15)
    
    def getRandomFriends(self, numberOfFriends = 50):
        friends = []
        for i in range(numberOfFriends):
            friends.append(str(int(random.uniform(1, self.maxProfiles))))
        
        return friends
    
    def getCurrentNationality(self, currentProfileIndex):
        currentProfileMass = currentProfileIndex / self.maxProfiles
        currentMass = 0
        for prob, nation in self.possibleNationalities.items():
            currentMass += prob
            if (currentProfileMass <= currentMass):
                return nation
        return "KR"
    
    def createControlledGraph(self):
        for profileIndex in range(1, self.maxProfiles + 1):
            numberOfFriends = self.getRandomNumberOfFriends()
            nation = self.getCurrentNationality(profileIndex)
            profileData = {
                "id": str(profileIndex),
                "country": nation,
                "isPublic": True,
                "friendCount": numberOfFriends
            }

            self.profiles[profileIndex] = profileData
            self.profileToFriends[profileIndex] = self.getRandomFriends(numberOfFriends)
            currentPercentage = profileIndex/self.maxProfiles
            print(f"{currentPercentage:.2%}%", end="\r", flush=True)
    
    def saveControlledGraph(self):
        print("Starting controlled Graph saving...")

        with open(self.profilesFile, 'w') as f:
            json.dump(self.profiles, f, indent=4, ensure_ascii=False)
        
        with open(self.friendsFile, "w") as f:
            json.dump(self.profileToFriends, f, indent=4, ensure_ascii=False)
        
        print("Graph saved successfully!")
    
creator = ControlledGraphCreator()

if __name__ == "__main__":
    creator.createControlledGraph()
    creator.saveControlledGraph()