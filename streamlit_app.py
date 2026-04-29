import logging

import requests
import streamlit as st
from dotenv import load_dotenv

from app.config import get_settings, setup_logging

load_dotenv()
setup_logging(get_settings().LOG_LEVEL)
logger = logging.getLogger(__name__)

settings = get_settings()
API_URL = settings.API_URL


def main():
    st.title("Drug Interaction Analysis - Prototype")

    menu = [
        "Check drug interactions",
        "Add article to MongoDB",
        "Vector search (Qdrant)",
        "View drug history (Postgres)"
    ]
    choice = st.sidebar.selectbox("Select functionality", menu)

    if choice == "Check drug interactions":
        st.subheader("Section: Check drug interactions")

        drugs_input = st.text_input("Give the names of the drugs, separated by commas.", value="Ibuprofen, Aspirin")

        if st.button("Check"):
            drug_list = [d.strip() for d in drugs_input.split(",") if d.strip()]

            payload = {"drug_list": drug_list}
            try:
                response = requests.post(f"{API_URL}/check_interactions", json=payload)
                if response.status_code == 200:
                    data = response.json()
                    st.write("**Drug (first on the list)**:", data.get("drug"))
                    st.write("**Description (from FDA or other source)**:", data.get("description", "No description"))
                    st.write("**AI recommendations**:", data.get("recommendations", "No recommendations"))
                    
                    if data.get("storage_warning"):
                        st.warning(f"⚠️ {data.get('storage_warning')}")
                elif response.status_code == 503:
                    error_data = response.json()
                    st.error(f"Błąd {response.status_code} – {error_data.get('detail', 'Usługa niedostępna')}")
                else:
                    st.error(f"Error {response.status_code} – interaction could not be tested.")
            except requests.exceptions.ConnectionError:
                st.error("Nie można połączyć się z serwerem API. Upewnij się, że backend działa.")
            except Exception as e:
                logger.error(f"Error occurred: {e}")
                st.error(f"An error occurred: {e}")

    elif choice == "Add article to MongoDB":
        st.subheader("Section: Add article to MongoDB")

        article_text = st.text_area("Paste article content (any text)")

        if st.button("Save in MongoDB"):
            payload = {"article_text": article_text}
            try:
                response = requests.post(f"{API_URL}/save_article", json=payload)
                if response.status_code == 200:
                    data = response.json()
                    if data.get("error"):
                        st.warning(f"⚠️ {data.get('error')}")
                    else:
                        st.success(f"Article saved in MongoDB, ID = {data.get('inserted_id')}")
                else:
                    st.error(f"Error {response.status_code} – failed to save the article.")
            except requests.exceptions.ConnectionError:
                st.error("Nie można połączyć się z serwerem API. Upewnij się, że backend działa.")
            except Exception as e:
                logger.error(f"Error occurred: {e}")
                st.error(f"An error occurred: {e}")

    elif choice == "Vector search (Qdrant)":
        st.subheader("Section: Vector Search")

        query_text = st.text_input("What do you look for in articles?", value="Interactions of ibuprofen with other drugs")

        if st.button("Search"):
            payload = {"query": query_text, "limit": 3}
            try:
                response = requests.post(f"{API_URL}/search_articles", json=payload)
                if response.status_code == 200:
                    results = response.json()
                    st.write("**Most related articles:**")
                    for r in results:
                        st.write(f"- **Score**: {r.get('score')}")
                        st.write(f"  Article content: {r.get('text', '')[:300]}...")
                elif response.status_code == 503:
                    error_data = response.json()
                    st.warning(f"⚠️ {error_data.get('detail', 'Wyszukiwanie wektorowe niedostępne')}")
                else:
                    st.error(f"Error {response.status_code} – failed to search for articles.")
            except requests.exceptions.ConnectionError:
                st.error("Nie można połączyć się z serwerem API. Upewnij się, że backend działa.")
            except Exception as e:
                logger.error(f"Error occurred: {e}")
                st.error(f"An error occurred: {e}")

    else:
        st.subheader("Section: View drug history (Postgres)")
        
        if st.button("Show all drugs"):
            try:
                response = requests.get(f"{API_URL}/list_drugs")
                if response.status_code == 200:
                    drugs_data = response.json()
                    st.write("**List of drugs in the database:**")
                    for item in drugs_data:
                        st.write(f"- ID: {item.get('id')} | Name: {item.get('drug_name')} | Description: {item.get('interactions')}")
                elif response.status_code == 503:
                    error_data = response.json()
                    st.error(f"Błąd {response.status_code} – {error_data.get('detail', 'Usługa niedostępna')}")
                else:
                    st.error(f"Error {response.status_code} – failed to retrieve drug history.")
            except requests.exceptions.ConnectionError:
                st.error("Nie można połączyć się z serwerem API. Upewnij się, że backend działa.")
            except Exception as e:
                logger.error(f"Error occurred: {e}")
                st.error(f"An error occurred: {e}")


if __name__ == "__main__":
    main()
