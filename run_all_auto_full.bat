python -m src.main --mode all --limit 20
python -m src.analysis.clean_data
python -m src.analysis.generate_comparisons
python -m src.analysis.generate_insights
python -m src.analysis.generate_charts
python -m src.analysis.compare_product --product quarter_pounder
python -m src.analysis.compare_product --product big_mac
python -m src.analysis.compare_product --product nuggets_10
python -m streamlit run dashboard/app.py
