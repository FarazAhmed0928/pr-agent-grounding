import csv
import json
import urllib.request
import urllib.error


def get_nested_value(record: dict, field_path: str, default=""):
    """Retrieve a value from a dict, supporting dot notation for nested keys."""
    value = record
    for key in field_path.split("."):
        if isinstance(value, dict) and key in value:
            value = value[key]
        else:
            return default
    return value


def json_url_to_csv(url: str, fields: list[str], output_file: str) -> None:
    """Download JSON from a URL and write selected fields to a CSV file."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Python-JSON-to-CSV/1.0"},
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            data = json.loads(response.read().decode(charset))
    except urllib.error.URLError as e:
        raise RuntimeError(f"Failed to fetch URL: {e}") from e
    except json.JSONDecodeError as e:
        raise ValueError(f"Response is not valid JSON: {e}") from e

    # Normalize to a list of records
    if isinstance(data, dict):
        records = [data]
    elif isinstance(data, list):
        records = data
    else:
        raise ValueError("Expected JSON object or array of objects.")

    with open(output_file, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()

        for item in records:
            if not isinstance(item, dict):
                continue
            row = {field: get_nested_value(item, field) for field in fields}
            writer.writerow(row)

    print(f"Saved {len(records)} rows to {output_file}")


if __name__ == "__main__":
    # Example using a public test API
    URL = "https://jsonplaceholder.typicode.com/users"
    SELECTED_FIELDS = ["id", "name", "email", "address.city", "company.name"]
    OUTPUT_CSV = "users.csv"

    json_url_to_csv(URL, SELECTED_FIELDS, OUTPUT_CSV)
