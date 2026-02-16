import os
import pandas as pd
import itertools
import networkx as nx

STARTING_ROW = 1
IMPACT_CATEGORIES = ['people', 'property', 'enviroment', 'critical functions']
LIKERT_SCALE = ['very low', 'low', 'moderate', 'high', 'very high']
FOLDER = "results"
FILE = "survey.xlsx"

# -----------------------
# LOAD DATA
# -----------------------
df = pd.read_excel(FILE)

# Get the columns for all data
df = pd.read_excel(FILE, header=0)
headers = df.columns.str.strip().str.lower().tolist()

def get_col(title):
    try:
        return headers.index(title.strip())
    except ValueError:
        return None  

# Get ranking results from folder
def load_rankings_from_folder(folder="results"):
    ballots = []

    for filename in os.listdir(folder):
        if filename.endswith(".xlsx"):
            filepath = os.path.join(folder, filename)

            df = pd.read_excel(filepath)

            # Get column B (index 1), drop blanks, normalize
            ranking = (
                df.iloc[3:18, 2]
                .dropna()
                .astype(str)
                .str.strip()
                .str.lower()
                .tolist()
            )

            if ranking:  # avoid empty files
                ballots.append(ranking)

    return ballots

ballots = load_rankings_from_folder(FOLDER)

# Get list of all unique options
items = sorted(set(
    item for ballot in ballots for item in ballot
))

# Create dict for options impact on categories
impact = {}

for item in items:
    impact[item] = {}
    for category in IMPACT_CATEGORIES:
        col = get_col(f"{item}.{category}")
        if col:
            impact[item][category] = df.iloc[STARTING_ROW:, col].dropna().apply(
                lambda x: str(x).strip()
            ).tolist()


# -----------------------
# 1. PAIRWISE COMPARISONS
# -----------------------
pairwise = { (a,b):0 for a,b in itertools.permutations(items,2) }

for ballot in ballots:
    ranking_position = {item: rank for rank, item in enumerate(ballot)}
    
    for a,b in itertools.permutations(items,2):
        if ranking_position[a] < ranking_position[b]:
            pairwise[(a,b)] += 1

# -----------------------
# 2. COMPUTE VICTORY MARGINS
# -----------------------
victories = []

for a,b in itertools.combinations(items,2):
    margin = pairwise[(a,b)] - pairwise[(b,a)]
    if margin > 0:
        victories.append((a,b,margin))
    elif margin < 0:
        victories.append((b,a,-margin))

# Sort strongest wins first
victories.sort(key=lambda x: x[2], reverse=True)

# -----------------------
# 3. RANKED PAIRS LOCKING
# -----------------------
G = nx.DiGraph()
G.add_nodes_from(items)

for winner, loser, margin in victories:
    G.add_edge(winner, loser)
    if not nx.is_directed_acyclic_graph(G):
        G.remove_edge(winner, loser)

# -----------------------
# 4. FINAL RANKING
# -----------------------
ranking = list(nx.topological_sort(G))

'''
print("\nFinal Tideman Ranking:\n")
for i, item in enumerate(ranking, 1):
    print(f"{i}. {item}")
'''

# -----------------------
# 4. DETERMINE IMPACTS
# -----------------------

def sorted_int_list(list):
    int_list = []
    for ele in list:
        ele = str(ele).strip().lower()
        int_list.append(LIKERT_SCALE.index(ele))
    
    int_list.sort()

    return int_list

def get_median(lst):
    array = sorted_int_list(lst)
    n = len(array)
    if n == 0:
        return None
    if n % 2 == 1:
        med_idx = n // 2
    else:
        med_idx = round((array[n//2 - 1] + array[n//2]) / 2)
    return LIKERT_SCALE[med_idx]

def get_score(rank, median):
    return ranking.index(rank) * (LIKERT_SCALE.index(median)+1)

# -----------------------
# 5. CREATE FINAL DICT
# -----------------------

# Create lists for each category
final_data = {
    "User Rating": range(1, len(ranking)+1),
    "Hazard Score": range(len(ranking), 0, -1),
    "Threat/Hazard": [],
}

# Capitalize ranks for display
for rank in ranking:
    final_data["Threat/Hazard"].append(rank.title())

# Add impact categories to final
for category in IMPACT_CATEGORIES:
    vul_key = f"Vulnerability for {category.capitalize()}"
    score_key = f"Score ({category})"
    vul_array = []
    score_array = []
    for rank in ranking:
        median = get_median(impact[rank][category])
        vul_array.append(median)
        score_array.append(get_score(rank, median))
    final_data[vul_key] = vul_array
    final_data[score_key] = score_array

# scoring functions
def get_risk_scores(idx):
    likelihood = len(ranking) - idx
    m = 1 # for geometric mean
    s = 0 # for standard risk modeling
    
    for category in IMPACT_CATEGORIES:
        score_key = f"Score ({category})"
        # print(f"final_data = {final_data}")
        value = max(1, final_data[score_key][idx])  # prevent zero collapse
        m *= value
        s += value

    gm = round(m ** (1 / len(IMPACT_CATEGORIES)))
    avg = round(s / len(IMPACT_CATEGORIES))

    return [ likelihood * gm, likelihood * avg]

# add scores
final_data["GM Risk"] = []
final_data["Std Risk"] = []

for i in range(0, len(ranking)):
    gms, avgs = get_risk_scores(i)
    final_data["GM Risk"].append(gms)
    final_data["Std Risk"].append(avgs)
    

# -----------------------
#  Convert to DataFrame 
# -----------------------

output_df = pd.DataFrame(final_data)

# -----------------------
#     Save to Excel
# -----------------------
output_df.to_excel("tideman_ranking.xlsx", index=False)

print("Tideman ranking saved to 'tideman_ranking.xlsx'")
