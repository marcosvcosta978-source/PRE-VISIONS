import requests, json, datetime

today = datetime.datetime.now().strftime('%Y-%m-%d')
headers = {'x-apisports-key': 'd545c59b05975a981a383824335bd416'}

print("Testing Fixtures...")
r = requests.get(f'https://v3.football.api-sports.io/fixtures?date={today}', headers=headers)
data = r.json()
print(f'Status: {r.status_code}')
print(f'Errors: {data.get("errors")}')
print(f'Fixtures count: {data.get("results")}')
if data.get("response"):
    print(f'Keys: {data["response"][0].keys()}')
    match_id = data["response"][0]["fixture"]["id"]
    team_a = data["response"][0]["teams"]["home"]["id"]
    team_b = data["response"][0]["teams"]["away"]["id"]
    print(f'Match ID: {match_id}')
    
    print("\nTesting H2H...")
    h2h_r = requests.get(f'https://v3.football.api-sports.io/fixtures/headtohead?h2h={team_a}-{team_b}', headers=headers)
    print(f'H2H Results: {h2h_r.json().get("results")}')
