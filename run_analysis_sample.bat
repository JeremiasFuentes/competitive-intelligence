python -m src.analysis.clean_data --input data/raw/sample_competitive_scraping.csv
python -m src.analysis.generate_comparisons
python -m src.analysis.generate_insights
python -m src.analysis.generate_charts
python -m streamlit run dashboard/app.py
