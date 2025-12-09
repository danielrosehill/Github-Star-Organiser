#!/usr/bin/env python3
"""
Fetch GitHub starred repositories and save to JSON.

Requires:
- GITHUB_TOKEN environment variable (or in .env file)
- Your GitHub username

Usage:
    python fetch_stars.py <username>
    python fetch_stars.py danielrosehill
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

GITHUB_API_BASE = "https://api.github.com"
PER_PAGE = 100  # Maximum allowed by GitHub API


def fetch_starred_repos(username: str, token: str) -> list[dict]:
    """
    Fetch all starred repositories for a user.

    Uses the star+json media type to get the starred_at timestamp.
    """
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.star+json",  # Required for starred_at
        "X-GitHub-Api-Version": "2022-11-28",
    }

    all_stars = []
    page = 1

    print(f"Fetching starred repos for {username}...")

    while True:
        url = f"{GITHUB_API_BASE}/users/{username}/starred"
        params = {"per_page": PER_PAGE, "page": page}

        response = requests.get(url, headers=headers, params=params)

        if response.status_code == 401:
            print("Error: Invalid or expired GitHub token")
            sys.exit(1)
        elif response.status_code == 403:
            # Check if rate limited
            remaining = response.headers.get("X-RateLimit-Remaining", "?")
            reset_time = response.headers.get("X-RateLimit-Reset", "?")
            print(f"Error: Rate limited. Remaining: {remaining}")
            if reset_time != "?":
                reset_dt = datetime.fromtimestamp(int(reset_time))
                print(f"Rate limit resets at: {reset_dt}")
            sys.exit(1)
        elif response.status_code != 200:
            print(f"Error: API returned status {response.status_code}")
            print(response.text)
            sys.exit(1)

        data = response.json()

        if not data:
            break

        # Extract relevant fields
        for item in data:
            starred_at = item.get("starred_at")
            repo = item.get("repo", {})

            star_entry = {
                "repo_details": {
                    "url": repo.get("html_url"),
                    "full_name": repo.get("full_name"),
                    "description": repo.get("description"),
                    "star_count": repo.get("stargazers_count"),
                },
                "user_notes": {
                    "starred_at": starred_at,
                },
            }
            all_stars.append(star_entry)

        print(f"  Page {page}: fetched {len(data)} repos (total: {len(all_stars)})")

        # Check if there are more pages
        if len(data) < PER_PAGE:
            break

        page += 1

    return all_stars


def save_to_json(stars: list[dict], output_path: Path) -> None:
    """Save starred repos to JSON file."""
    output = {
        "fetched_at": datetime.now(tz=timezone.utc).isoformat(),
        "total_count": len(stars),
        "stars": stars,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"\nSaved {len(stars)} starred repos to {output_path}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python fetch_stars.py <github_username>")
        print("Example: python fetch_stars.py danielrosehill")
        sys.exit(1)

    username = sys.argv[1]

    # Get token from environment
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        print("Error: GITHUB_TOKEN environment variable not set")
        print("Add it to .env file or export it:")
        print("  export GITHUB_TOKEN=ghp_your_token_here")
        sys.exit(1)

    # Fetch stars
    stars = fetch_starred_repos(username, token)

    # Sort by starred_at date (newest first)
    stars.sort(key=lambda x: x.get("user_notes", {}).get("starred_at") or "", reverse=True)

    # Save to JSON (in data/ folder at repo root)
    output_path = Path(__file__).parent.parent / "data" / "stars.json"
    save_to_json(stars, output_path)

    # Print summary
    print(f"\nSummary:")
    print(f"  Total starred repos: {len(stars)}")
    if stars:
        newest = stars[0]
        oldest = stars[-1]
        newest_date = newest['user_notes']['starred_at']
        oldest_date = oldest['user_notes']['starred_at']
        print(f"  Newest star: {newest['repo_details']['full_name']} ({newest_date[:10] if newest_date else 'unknown'})")
        print(f"  Oldest star: {oldest['repo_details']['full_name']} ({oldest_date[:10] if oldest_date else 'unknown'})")


if __name__ == "__main__":
    main()
