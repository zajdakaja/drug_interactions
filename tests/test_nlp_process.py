from app.nlp_process import extract_drug_names, parse_html_content

def test_extract_drug_names():
    text = "Aspirin and Ibuprofen are common drugs."
    drugs = extract_drug_names(text)
    assert "Aspirin" in drugs
    assert "Ibuprofen" in drugs

def test_parse_html_content():
    html = "<div><h1>Title</h1><p>Paragraph with   multiple spaces.</p></div>"
    text = parse_html_content(html)
    assert text == "Title Paragraph with multiple spaces."
