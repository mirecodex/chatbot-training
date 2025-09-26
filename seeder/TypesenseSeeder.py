import os
import sys
import json
import uuid
import requests
from dotenv import load_dotenv

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()

import typesense
from app.services.EmbeddingService import embedding_service

class SiloamDataSeeder:
    def __init__(self):
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required")
        
        self.typesense_client = typesense.Client({
            'nodes': [{
                'host': os.getenv('TYPESENSE_HOST', 'localhost'),
                'port': os.getenv('TYPESENSE_PORT', '8108'),
                'protocol': os.getenv('TYPESENSE_PROTOCOL', 'http')
            }],
            'api_key': os.getenv('TYPESENSE_API_KEY', 'local'),
            'connection_timeout_seconds': 5,
            'retry_interval_seconds': 2
        })
        
        self.SILOAM_FAQ_API = "https://mysiloam-api.siloamhospitals.com/be-publish/faqs?locale=id"
        self.FAQ_COLLECTION_NAME = "siloam_faqs_openai"
        self.HOSPITAL_COLLECTION_NAME = "siloam_hospitals"
        
        print(f"Initialized seeder with OpenAI API key: {self.openai_api_key[:10]}...")
    
    def fetch_siloam_faqs(self):
        try:
            print("Fetching FAQs from Siloam API...")
            response = requests.get(self.SILOAM_FAQ_API, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            if 'data' in data and isinstance(data['data'], list):
                all_faqs = []
                for category in data['data']:
                    if 'faqs' in category and isinstance(category['faqs'], list):
                        all_faqs.extend(category['faqs'])
                print(f"Successfully fetched {len(all_faqs)} FAQs from {len(data['data'])} categories")
                return all_faqs
            else:
                if isinstance(data, list):
                    print(f"Response is a list with {len(data)} items")
                    return data
                elif 'items' in data:
                    print(f"Found 'items' at root level with {len(data['items'])} items")
                    return data['items']
                elif 'faqs' in data:
                    print(f"Found 'faqs' key with {len(data['faqs'])} items")
                    return data['faqs']
                else:
                    print("No FAQs found in API response")
                    return []
        except Exception as e:
            print(f"Error fetching FAQs: {e}")
            return []
    
    def setup_faq_collection(self):
        print("Setting up FAQ collection...")
        schema = {
            'name': self.FAQ_COLLECTION_NAME,
            'enable_nested_fields': True,
            'token_separators': [' ', ',', '.', '(', ')', '-', '/', '?', '&', '+', 'x'],
            'fields': [
                {'name': 'id', 'type': 'string'},
                {'name': 'question', 'type': 'string'},
                {'name': 'answer', 'type': 'string'},
                {
                    'name': 'embedding',
                    'type': 'float[]',
                    'num_dim': 1536
                }
            ]
        }
        
        try:
            self.typesense_client.collections[self.FAQ_COLLECTION_NAME].delete()
            print(f"Deleted existing collection: {self.FAQ_COLLECTION_NAME}")
        except:
            pass
        
        self.typesense_client.collections.create(schema)
        print(f"Created collection: {self.FAQ_COLLECTION_NAME}")
    
    def index_faqs_to_typesense(self, faqs):
        if not faqs:
            print("No FAQs to index")
            return
        
        print(f"Processing {len(faqs)} FAQs...")
        documents = []    
        questions = []
        valid_faqs = []
        
        for faq in faqs:
            question = faq.get('question', '')
            answer = faq.get('answer', '')
            
            if question and answer:
                questions.append(question)
                valid_faqs.append(faq)
        
        if not questions:
            print("No valid FAQs to process")
            return
        
        print(f"Generating embeddings for {len(questions)} questions...")
        batch_size = 100
        all_embeddings = []
        
        for i in range(0, len(questions), batch_size):
            batch_questions = questions[i:i+batch_size]
            print(f"Processing batch {i//batch_size + 1}/{(len(questions)-1)//batch_size + 1}")
            
            try:
                batch_embeddings = embedding_service.embed_documents(batch_questions)
                all_embeddings.extend(batch_embeddings)
                print(f"✓ Generated embeddings for {len(batch_questions)} questions")
            except Exception as e:
                print(f"Error generating embeddings for batch {i//batch_size + 1}: {e}")
                # Fallback to individual generation
                for question in batch_questions:
                    try:
                        embedding = embedding_service.embed_query(question)
                        all_embeddings.append(embedding)
                    except Exception as e2:
                        print(f"Error generating embedding for question: {e2}")
                        all_embeddings.append([0.0] * 1536)
        
        # Create documents
        for i, (faq, embedding) in enumerate(zip(valid_faqs, all_embeddings)):
            doc = {
                'id': str(uuid.uuid4()),
                'question': faq['question'],
                'answer': faq['answer'],
                'embedding': embedding
            }
            documents.append(doc)
        
        # Index to Typesense
        if documents:
            print(f"Indexing {len(documents)} documents to Typesense...")
            batch_size = 50
            batches = [documents[i:i + batch_size] for i in range(0, len(documents), batch_size)]
            
            for i, batch in enumerate(batches):
                json_docs = [json.dumps(doc, ensure_ascii=False) for doc in batch]
                payload = '\n'.join(json_docs).encode('utf-8')
                
                try:
                    res = self.typesense_client.collections[self.FAQ_COLLECTION_NAME].documents.import_(payload, {'action': 'upsert'})
                    
                    all_lines = [line.strip() for line in res.splitlines()]
                    if any(line != '{"success":true}' for line in all_lines):
                        print(f"Error in batch {i+1}: {res}")
                    else:
                        print(f"batch {i+1}/{len(batches)} indexed successfully")
                except Exception as e:
                    print(f"Error indexing batch {i+1}: {e}")
            
            print(f"successfully indexed {len(documents)} FAQs to Typesense with OpenAI embeddings")
        else:
            print("No valid FAQs to index")
    
    def setup_hospital_collection(self):
        print("Setting up hospital collection...")
        
        stop_words_data = {
            "id": "hospital_stop_words",
            "stopwords": ['siloam', 'siloam hospitals', 'siloam hospital', 'rs', 'rumah sakit']
        }
        
        try:
            self.typesense_client.stopwords.upsert("hospital_stop_words", stop_words_data)
            print("hospital stopwords created/updated")
        except Exception as e:
            print(f"error creating stopwords: {e}")
        
        existing_collections = [col['name'] for col in self.typesense_client.collections.retrieve()]
        
        if self.HOSPITAL_COLLECTION_NAME not in existing_collections:
            hospital_schema = {
                'name': self.HOSPITAL_COLLECTION_NAME,
                'fields': [
                    {'name': 'id', 'type': 'string'},
                    {'name': 'code', 'type': 'string'},
                    {'name': 'name', 'type': 'string'},
                    {'name': 'address', 'type': 'string', 'facet': True},
                ]
            }
            self.typesense_client.collections.create(hospital_schema)
            print(f"created collection: {self.HOSPITAL_COLLECTION_NAME}")
        else:
            print(f"collection {self.HOSPITAL_COLLECTION_NAME} already exists")
    
    def import_hospitals_to_typesense(self, hospital_file_path):
        hospital_data = []
        
        try:
            print(f"loading hospitals from: {hospital_file_path}")
            with open(hospital_file_path, 'r', encoding='utf-8') as file:
                for line in file:
                    line = line.strip()
                    if line:
                        hospital = json.loads(line)
                        hospital_data.append(hospital)
            
            print(f"loaded {len(hospital_data)} hospital records from JSON")
            
            if hospital_data:
                result = self.typesense_client.collections[self.HOSPITAL_COLLECTION_NAME].documents.import_(
                    hospital_data, 
                    {'action': 'upsert'}
                )
                print(f"imported {len(hospital_data)} hospitals to Typesense")
            
            return hospital_data
            
        except Exception as e:
            print(f"Error importing hospitals: {e}")
            return []
    
    def seed_all_data(self, hospital_file_path=None):        
        # Seed FAQs
        print("\n seeding FAQ data")
        self.setup_faq_collection()
        faqs = self.fetch_siloam_faqs()
        self.index_faqs_to_typesense(faqs)
        
        # Seed hospitals
        print("\nseeding Hospital Tool data")
        self.setup_hospital_collection()
        
        if hospital_file_path and os.path.exists(hospital_file_path):
            self.import_hospitals_to_typesense(hospital_file_path)
        else:
            print(f"Hospital file not found: {hospital_file_path}")
            print("Skipping hospital import")
        
        print("Done seeding data!")

def main():
    try:
        seeder = SiloamDataSeeder()
        
        possible_paths = [
            os.path.join(os.path.dirname(__file__), "..", "assets", "hospital.json"),
            "/Users/miracleray/Documents/Work/Bithealth/training-siloam/Day-8/hospital.json",
            "assets/hospital.json",
            "hospital.json"
        ]
        
        hospital_file_path = None
        for path in possible_paths:
            if os.path.exists(path):
                hospital_file_path = path
                break
        
        if hospital_file_path:
            print(f"Using hospital file: {hospital_file_path}")
        else:
            print("Hospital file not found in any expected location")
        
        seeder.seed_all_data(hospital_file_path)
        
    except ValueError as e:
        print(f"configuration rrror: {e}")
        print("init the OPENAI_API_KEY in .env file")
    except Exception as e:
        print(f"seeding error : {e}")

if __name__ == "__main__":
    main()