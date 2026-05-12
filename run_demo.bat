python -m src.main --mode demo --limit 3
python -m src.analysis.clean_data
python -m src.analysis.generate_comparisons
python -m src.analysis.generate_insights
python -m src.analysis.generate_charts
python -m streamlit run dashboard/app.py
