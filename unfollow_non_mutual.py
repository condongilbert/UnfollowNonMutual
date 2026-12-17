import requests
import time
import os
import argparse
from dotenv import load_dotenv  

load_dotenv()
# Create an .env file and update the fields with your github info(be sure to enable the 'user' scope when creating token)
GITHUB_USERNAME = os.getenv("GITHUB_USERNAME")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
ignore_list_str = os.getenv("IGNORE_LIST", "")
IGNORE_LIST = set(user.strip() for user in ignore_list_str.split(",") if user.strip())


BASE_URL = "https://api.github.com"
HEADERS = {
    "Authorization": f"token {GITHUB_TOKEN}",
    "Accept": "application/vnd.github.v3+json"
}

def github_request(method, url, expected=200):
    try:
        response = method(url, headers=HEADERS, timeout=30)
    except requests.RequestException as exc:
        raise SystemExit(f"GitHub request failed ({type(exc).__name__}) for {url}") from None
    if response.status_code != expected:
        hint = {
            401: "GitHub rejected GITHUB_TOKEN. Check for an invalid, expired or revoked token.",
            403: "Check token permissions and API rate limits.",
            404: "Check the username and token access.",
            429: "Rate limit reached. Try again later.",
        }.get(response.status_code, "Request failed.")
        raise SystemExit(f"GitHub HTTP {response.status_code} for {url}. {hint}")
    return response


def verify_account():
    missing = [name for name, value in (("GITHUB_TOKEN", GITHUB_TOKEN),
                                       ("GITHUB_USERNAME", GITHUB_USERNAME))
               if not value or not value.strip()]
    if missing:
        raise SystemExit(f"Missing {', '.join(missing)}. Set in .env or your shell.")
    login = github_request(requests.get, f"{BASE_URL}/user").json()["login"]
    if login.casefold() != GITHUB_USERNAME.casefold():
        raise SystemExit("Token belongs to a different account than GITHUB_USERNAME.")
    print(f"Authenticated as {login}")


def get_paginated_list(url):
    """Fetch all pages of a paginated GitHub API response."""
    results = set()
    page = 1
    while True:
        response = github_request(requests.get, f"{url}?per_page=100&page={page}")
        users = response.json()
        if not isinstance(users, list):
            raise SystemExit("Unexpected GitHub list response.")
        if not users:
            break
        results.update(user['login'] for user in users)
        page += 1
    return results

def get_following():
    """Get a list of users you are following."""
    return get_paginated_list(f"{BASE_URL}/users/{GITHUB_USERNAME}/following")

def get_followers():
    """Get a list of users following you."""
    return get_paginated_list(f"{BASE_URL}/users/{GITHUB_USERNAME}/followers")

def unfollow_users(users_to_unfollow, dry_run=False):
    """Unfollow users who don't follow back."""
    for user in users_to_unfollow:
        if dry_run:
            print(f"🔍 Would unfollow {user} (dry-run mode)")
        else:
            url = f"{BASE_URL}/user/following/{user}"
            github_request(requests.delete, url, expected=204)
            print(f"✅ Unfollowed {user}")
            time.sleep(1)  # Avoid rate limits

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Unfollow non-mutual GitHub follows.")
    parser.add_argument("--dry-run", action="store_true", help="Preview unfollow actions without executing them.")
    args = parser.parse_args()

    verify_account()
    following = get_following()
    followers = get_followers()

    #update ignore list with followers you would like to follow even if they are not following you back ie #important users who you dont expect a follow from eg microsoft
    non_mutuals = following - followers - IGNORE_LIST  # Users you follow who don't follow back
    if non_mutuals:
        print(f"Found {len(non_mutuals)} users who don't follow back...")
        if args.dry_run:
            print("Dry-run mode: Previewing unfollow actions.")
            unfollow_users(non_mutuals, dry_run=True)
        else:
            print("Unfollowing users...")
            unfollow_users(non_mutuals)
    else:
        print("✅ No non-mutual follows found.")

    #find potential new users to follow 
    #find collaborators of your followers and see if you want to follow them
    #python unfollow_non_mutual.py --dry-run 