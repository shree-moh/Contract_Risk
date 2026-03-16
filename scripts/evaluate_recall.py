import pandas as pd
import re
from pathlib import Path


def evaluate_recall():
    # 1. LOAD FILES
    # Use raw strings (r'...') or forward slashes to avoid escape character issues
    ours_file = r'C:\Users\srima\Desktop\A3_SETS\contract_analysis_project\output\ai_risk_report.xlsx'
    ref_file = r'C:\Users\srima\Desktop\A3_SETS\contract_analysis_project\reference\독소조항 사례.xlsx'

    # Define output directory
    OUTPUT_DIR = Path("C:/Users/srima/Desktop/A3_SETS/contract_analysis_project/output")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)  # Create directory if it doesn't exist

    print("Loading files...")
    df_ours = pd.read_excel(ours_file)

    # Loading Reference file (Assuming data starts at row 2 based on our previous check)
    df_ref = pd.read_excel(ref_file, header=None)

    # Extract the requirements column (Column F / Index 5)
    # We drop the first 2 header rows
    ground_truth_list = df_ref.iloc[3:, 5].dropna().tolist()

    # 2. PREPARE OUR DATA FOR SEARCHING
    # Combine all relevant text columns into one large string per row to ensure we don't miss anything
    df_ours['searchable_text'] = (
            df_ours['match'].fillna('') + " " +
            df_ours['context'].fillna('') + " " +
            df_ours['reason'].fillna('') + " " +
            df_ours['section_heading'].fillna('')
    ).str.lower()  # Convert to lower case for case-insensitive search

    # 3. DEFINE KEYWORD MAPPING (The "Bridge")
    # Since Reference file is Korean/English and ours is English, we map the requirements to keywords.
    keyword_map = {
        "Masan": ["masan", "pier no.4", "pier no 4"],
        "Derrick": ["derrick", "ship-geared", "ship geared"],
        "Effective Date": ["effective date"],
        "LD 조건": ["liquidated damages", "pro-rate", "item by item"],
        "Parent Company Guarantee": ["parent company guarantee", "pcg"],
        "Insurance": ["insurance"],
        "Remote Access": ["remote access"],
        "Limitation of Liability": ["limitation of liability", "limit of liability"],
        "Consequential": ["consequential loss", "indirect damages", "loss of profit"],
        "Combined single insurance": ["combined single limit", "10m", "10,000,000"],
        "준거법": ["governing law", "jurisdiction"],
        "수금조건": ["payment", "letter of credit", "insurance certificate"],
        "PAC": ["pac", "provisional acceptance", "provisional close out"],
        "납기 지연": ["demurrage", "detention", "dead freight"],
    }

    # 4. PERFORM EVALUATION
    results = []
    found_count = 0
    total_count = 0

    print(f"\nEvaluating {len(ground_truth_list)} items from Reference list...\n")

    for req in ground_truth_list:
        total_count += 1

        # Determine which keywords to look for
        search_terms = []

        # Find matching key in our map
        mapped = False
        for map_key, terms in keyword_map.items():
            if map_key in req:
                search_terms = terms
                mapped = True
                break

        # If no map found, try to just find English words in the requirement string
        if not mapped:
            # Simple fallback: extract english words > 4 chars
            search_terms = [w.lower() for w in re.findall(r'[a-zA-Z]{4,}', req)]
            if not search_terms:
                search_terms = ["(Manual Check Needed)"]

        # Check if ANY of the search terms exist in our file
        is_found = False
        evidence = "N/A"

        if search_terms and search_terms[0] != "(Manual Check Needed)":
            for term in search_terms:
                # Check if term exists in any row
                matches = df_ours[df_ours['searchable_text'].str.contains(term, regex=False)]
                if not matches.empty:
                    is_found = True
                    found_count += 1
                    # Grab the first match as evidence
                    evidence = matches.iloc[0]['match'][:50] + "..."
                    break

        results.append({
            "Requirement": req[:40] + "...",  # Truncate for display
            "Status": "✅ FOUND" if is_found else "❌ MISSING",
            "Keywords Used": search_terms,
            "Evidence": evidence
        })

    # 5. CALCULATE RECALL
    recall_score = (found_count / total_count) * 100

    # 6. OUTPUT REPORT
    results_df = pd.DataFrame(results)

    print("-" * 60)
    print(f"FINAL RECALL SCORE: {recall_score:.2f}%")
    print(f"Found {found_count} out of {total_count} requirements.")
    print("-" * 60)
    print("\nDetailed Breakdown:")
    print(results_df[['Requirement', 'Status', 'Keywords Used']])

    # Save to CSV in the specified output directory
    output_file = OUTPUT_DIR / 'recall_evaluation_results.csv'
    results_df.to_csv(output_file, index=False, encoding='utf-8-sig')
    print(f"\n Results saved to '{output_file}'")


if __name__ == "__main__":
    evaluate_recall()
