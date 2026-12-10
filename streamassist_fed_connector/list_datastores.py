import json
import subprocess
import urllib.request
import urllib.error

def list_datastores():
    # Load config.json
    try:
        with open("config.json", "r") as f:
            config = json.load(f)
    except FileNotFoundError:
        print("Error: config.json not found in the current directory.")
        return

    project_id = config.get("gcp", {}).get("project_id")
    location = config.get("gcp", {}).get("location", "global")

    if not project_id:
        print("Error: project_id not configured in config.json under gcp.")
        return

    # Run gcloud command to print access token
    try:
        token_process = subprocess.run(
            ["gcloud", "auth", "print-access-token"],
            capture_output=True,
            text=True,
            check=True
        )
        access_token = token_process.stdout.strip()
    except Exception as e:
        print("Error getting gcloud access token. Please run 'gcloud auth login' first.")
        print(f"Details: {str(e)}")
        return

    url = f"https://discoveryengine.googleapis.com/v1/projects/{project_id}/locations/{location}/collections/default_collection/dataStores"

    req = urllib.request.Request(url)
    req.add_header("Authorization", f"Bearer {access_token}")
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Goog-User-Project", project_id)

    print(f"Listing all Data Stores in project '{project_id}', location '{location}'...\n")

    import ssl
    ctx = ssl._create_unverified_context()

    try:
        with urllib.request.urlopen(req, context=ctx) as response:
            res_body = response.read().decode("utf-8")
            data = json.loads(res_body)
            datastores = data.get("dataStores", [])
            if not datastores:
                print("No data stores found.")
            else:
                for ds in datastores:
                    name = ds.get("name")
                    display_name = ds.get("displayName")
                    print(f"- Display Name: {display_name}")
                    print(f"  Resource Path: {name}")
                    print("-" * 50)
    except urllib.error.HTTPError as e:
        print(f"HTTP Error: {e.code}")
        print(e.read().decode("utf-8"))
    except Exception as e:
        print(f"An error occurred: {str(e)}")

if __name__ == "__main__":
    list_datastores()
