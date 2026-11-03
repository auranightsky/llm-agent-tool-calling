from pathlib import Path
import pandas as pd

# Find the main project directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Define the CSV location
CSV_PATH = PROJECT_ROOT / "data" / "ai_courses.csv"

# Load the course dataset
COURSE_DATA = pd.read_csv(CSV_PATH)


def search_courses_local(course_name=None,department=None,professor=None):
    """
    Search the local PNU course catalogue.

    Parameters:
        course_name: Course name to search.
        department: Department name to search.
        professor: Professor name to search.

    Returns:
        Matching course records.
    """

    # Check whether at least one search condition exists
    if not course_name and not department and not professor:
        return {
            "source": "local_csv",
            "error": "Please provide a course name, department, or professor.",
            "results": []
        }

    # Create a copy of the original dataset
    results = COURSE_DATA.copy()

    # Search by course name
    if course_name:
        results = results[
            results["course_name"].astype(str).str.contains(
                course_name,
                case=False,
                na=False,
                regex=False
            )
        ]

    # Search by department
    if department:
        results = results[
            results["department"].astype(str).str.contains(
                department,
                case=False,
                na=False,
                regex=False
            )
        ]

    # Search by professor
    if professor:
        results = results[
            results["professor"].astype(str).str.contains(
                professor,
                case=False,
                na=False,
                regex=False
            )
        ]

    # Convert the results into dictionaries
    records = results.astype(object).where(pd.notna(results), None).to_dict(orient="records")

    # Return search results
    return {
        "source": "local_csv",
        "result_count": len(records),
        "results": records
    }


# Test the search function independently
if __name__ == "__main__":
    result = search_courses_local(course_name="기계학습")
    print(result)