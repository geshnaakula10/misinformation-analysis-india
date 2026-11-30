
import os
import csv
import json
import time
import argparse
import requests
import yaml

from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv


# --------------------------------------------------
# PROJECT PATHS AND CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_PATH = PROJECT_ROOT / "config" / "events.yaml"
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "factchecks"
LOG_PATH = PROJECT_ROOT / "logs" / "collection_log.csv"

API_URL = (
    "https://factchecktools.googleapis.com/v1alpha1/claims:search"
)

load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("GOOGLE_FACTCHECK_API_KEY")

PUBLISHER_FILTERS = {
    "unfiltered": None,
    "altnews": "altnews.in",
    "boomlive": "boomlive.in",
}

LANGUAGES = ["en", "hi"]


# --------------------------------------------------
# LOAD EVENT CONFIGURATION
# --------------------------------------------------

def load_events():
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    return config["events"]


# --------------------------------------------------
# COLLECTION LOG
# --------------------------------------------------

def log_collection(entry):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    file_exists = LOG_PATH.exists()

    fieldnames = [
        "timestamp",
        "event_id",
        "language",
        "query",
        "publisher_filter",
        "page_number",
        "records_returned",
        "status",
        "raw_file",
    ]

    with open(
        LOG_PATH,
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        if not file_exists or LOG_PATH.stat().st_size == 0:
            writer.writeheader()

        writer.writerow(entry)


# --------------------------------------------------
# SAVE RAW API RESPONSE
# --------------------------------------------------

def save_raw_response(
    response_data,
    event_id,
    language,
    publisher_name,
    run_id,
    page_number
):

    output_dir = (
        RAW_DIR
        / event_id
        / language
        / publisher_name
        / run_id
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / f"page_{page_number:03d}.json"

    # Preserve the original API response.
    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(
            response_data,
            file,
            ensure_ascii=False,
            indent=2
        )

    return output_file


# --------------------------------------------------
# GOOGLE FACT CHECK API REQUEST
# --------------------------------------------------

def fetch_query(
    event_id,
    language,
    query,
    publisher_name,
    publisher_domain,
    run_id,
    max_pages=None
):

    page_token = None
    page_number = 1
    total_records = 0

    print("\n------------------------------------------")
    print(f"Event: {event_id}")
    print(f"Language: {language}")
    print(f"Query: {query}")
    print(f"Publisher: {publisher_name}")
    print("------------------------------------------")

    while True:

        params = {
            "key": API_KEY,
            "query": query,
            "languageCode": language,
            "pageSize": 100,
        }

        if publisher_domain:
            params["reviewPublisherSiteFilter"] = publisher_domain

        if page_token:
            params["pageToken"] = page_token

        response = requests.get(
            API_URL,
            params=params,
            timeout=60
        )

        response.raise_for_status()

        response_data = response.json()

        # Save the unmodified response before processing it.
        raw_file = save_raw_response(
            response_data=response_data,
            event_id=event_id,
            language=language,
            publisher_name=publisher_name,
            run_id=run_id,
            page_number=page_number
        )

        claims = response_data.get("claims", [])
        record_count = len(claims)

        total_records += record_count

        log_collection({
            "timestamp": datetime.now().isoformat(),
            "event_id": event_id,
            "language": language,
            "query": query,
            "publisher_filter": publisher_name,
            "page_number": page_number,
            "records_returned": record_count,
            "status": "success",
            "raw_file": str(raw_file.relative_to(PROJECT_ROOT)),
        })

        print(
            f"Page {page_number}: "
            f"{record_count} records | "
            f"Saved: {raw_file.name}"
        )

        page_token = response_data.get("nextPageToken")

        if not page_token:
            break

        if max_pages and page_number >= max_pages:
            print("Reached the configured page limit.")
            break

        page_number += 1

        # Avoid sending requests too rapidly.
        time.sleep(0.2)

    print(f"Total records returned: {total_records}")

    return total_records


# --------------------------------------------------
# MAIN COLLECTION PROCESS
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Collect fact-checks from Google Fact Check Tools API"
    )

    parser.add_argument(
        "--pilot",
        action="store_true",
        help="Run only the first two queries per event and language."
    )

    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Maximum pages per query. Leave unset for all pages."
    )

    args = parser.parse_args()

    if not API_KEY:
        raise ValueError(
            "GOOGLE_FACTCHECK_API_KEY not found in project .env file."
        )

    events = load_events()

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    overall_total = 0
    stream_count = 0

    for event_id, event in events.items():

        print("\n\n==========================================")
        print(f"STARTING EVENT: {event_id}")
        print(event["event_name"])
        print("==========================================")

        search_queries = event.get("search_queries", {})

        for language in LANGUAGES:

            queries = search_queries.get(language, [])

            if not queries:
                print(
                    f"No {language} search queries configured "
                    f"for {event_id}"
                )
                continue

            # Pilot: first two phrases in each language.
            if args.pilot:
                queries = queries[:2]

            for query in queries:

                for publisher_name, publisher_domain in (
                    PUBLISHER_FILTERS.items()
                ):

                    try:
                        count = fetch_query(
                            event_id=event_id,
                            language=language,
                            query=query,
                            publisher_name=publisher_name,
                            publisher_domain=publisher_domain,
                            run_id=run_id,
                            max_pages=args.max_pages
                        )

                        overall_total += count
                        stream_count += 1

                    except requests.exceptions.RequestException as error:

                        print(
                            f"REQUEST FAILED | "
                            f"{event_id} | {language} | "
                            f"{publisher_name} | {query}"
                        )
                        print(error)

                        log_collection({
                            "timestamp": datetime.now().isoformat(),
                            "event_id": event_id,
                            "language": language,
                            "query": query,
                            "publisher_filter": publisher_name,
                            "page_number": "",
                            "records_returned": 0,
                            "status": f"error: {error}",
                            "raw_file": "",
                        })

                    time.sleep(0.2)

    print("\n\n==========================================")
    print("COLLECTION FINISHED")
    print("==========================================")
    print(f"Search streams completed: {stream_count}")
    print(f"Total API records returned: {overall_total}")
    print(f"Run ID: {run_id}")
    print(f"Raw data directory: {RAW_DIR}")
    print(f"Collection log: {LOG_PATH}")
    print("==========================================")


if __name__ == "__main__":
    main()
