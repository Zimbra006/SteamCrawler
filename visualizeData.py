import json
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


ISO_CODES = {}

def loadIsoCodes():
    isoData = {}
    with open("isoCodes.json", "r") as f:
        isoData = json.load(f)

    for country in isoData:
        ISO_CODES[country["alpha-2"]] = country["name"]


def plotProfileNationalities(profiles):
    profilesData = {}

    with open(profiles, "r") as f:
        profilesData = json.load(f)

    dfProfiles = pd.DataFrame.from_dict(profilesData, orient="index")
    totalProfiles = len(dfProfiles)

    # Filtrar apenas perfis que possuem país preenchido e contar frequências
    validCountries = dfProfiles[dfProfiles["country"].notna()]
    
    # Mapear para nomes sem ser código ISO
    validCountries["country"] = validCountries["country"].map(ISO_CODES)
    topCountries = validCountries["country"].value_counts().head(15)

    # Gerar o gráfico
    plt.figure(figsize=(12, 6))
    sns.barplot(x=topCountries.index, y=topCountries.values, palette="viridis")

    plt.title(
        f"Distribuição de Nacionalidades na Amostra da Steam\n(Total de Perfis Monitorados no Grafo: {totalProfiles})",
        fontsize=14,
        fontweight="bold",
    )
    plt.xlabel("País", fontsize=12)
    plt.ylabel("Quantidade de Perfis", fontsize=12)
    plt.grid(axis="y", linestyle="--", alpha=0.7)

    # Adicionar procentagem acima das barras
    for i, v in enumerate(topCountries.values):
        percentage = v / totalProfiles
        text = f"{percentage:.2%} ({v})"
        plt.text(i, v + (v * 0.01), text, ha="center", fontsize=10)

    plt.tight_layout()
    plt.savefig("distribuicaoNacionalidades.png")
    plt.show()


def plotSameNationalityPercentage(nationalities):
    with open(nationalities, "r") as f:
        nat_matrix = json.load(f)

    sameCountryPct = {}

    # Calcular a porcentagem de amigos do mesmo país para cada origem
    for country, friendsCounts in nat_matrix.items():
        totalFriends = sum(friendsCounts.values())

        if totalFriends > 0:
            # Pega a contagem de amigos que moram no mesmo país de origem
            sameCountryCount = friendsCounts.get(country, 0)
            percentage = (sameCountryCount / totalFriends) * 100
            sameCountryPct[country] = percentage

    # Converter o dicionário de resultados em DataFrame do Pandas
    dfPct = pd.DataFrame(
        list(sameCountryPct.items()), columns=["Country", "Percentage"]
    )

     # Mapear para nomes sem ser código ISO
    dfPct["Country"] = dfPct["Country"].map(ISO_CODES)

    # Vendo os maiores percentuais
    dfPctHead = dfPct.sort_values(by="Percentage", ascending=False).head(20)

    # Gerar o gráfico
    plt.figure(figsize=(14, 7))
    ax = sns.barplot(
        data=dfPctHead, x="Country", y="Percentage", palette="magma"
    )

    plt.title(
        "Homofilia Regional Alta",
        fontsize=14,
        fontweight="bold",
    )
    plt.xlabel("País", fontsize=12)
    plt.ylabel("% de Amigos no Mesmo País", fontsize=12)
    plt.ylim(0, 105)
    plt.grid(axis="y", linestyle="--", alpha=0.7)

    # Adicionar as porcentagens em cima das barras
    for p in ax.patches:
        ax.annotate(
            f"{p.get_height():.1f}%",
            (p.get_x() + p.get_width() / 2.0, p.get_height()),
            ha="center",
            va="center",
            xytext=(0, 8),
            textcoords="offset points",
            fontsize=9,
        )

    plt.tight_layout()
    plt.savefig("homofiliaNacionalidadesAlta.png")
    plt.show()


if __name__ == "__main__":
    loadIsoCodes()
    
    plotProfileNationalities("cache/profiles.json")
    plotSameNationalityPercentage("cache/nationalities.json")