"""
FAQ Matcher using Cosine Similarity
Matches user questions to most relevant FAQ answers
Supports local semantic search and Ollama RAG answering
"""

# Import torch first on Windows to avoid DLL conflicts with numpy/sklearn
try:
    import torch
except ImportError:
    pass

import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load env variables from .env file
load_dotenv()

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

try:
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    SKLEARN_AVAILABLE = True
except Exception:
    np = None
    TfidfVectorizer = None
    cosine_similarity = None
    SKLEARN_AVAILABLE = False

from preprocessor import TextPreprocessor


class FAQMatcher:
    """Match user questions to FAQ answers using cosine similarity"""
    
    def __init__(self, faqs_path='../data/faqs.json', threshold=0.3):
        """
        Initialize FAQ Matcher
        
        Args:
            faqs_path (str): Path to FAQ JSON file
            threshold (float): Minimum similarity score to return a match (0-1)
        """
        self.threshold = threshold
        self.faqs_path = faqs_path
        self.preprocessor = TextPreprocessor()
        self.faqs = self._load_faqs(faqs_path)
        
        # Load env configs
        self.use_semantic_search = os.getenv('USE_SEMANTIC_SEARCH', 'True').lower() == 'true'
        self.use_ollama_llm = os.getenv('USE_OLLAMA_LLM', 'True').lower() == 'true'
        self.ollama_base_url = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434').strip('/')
        self.ollama_llm_model = os.getenv('OLLAMA_LLM_MODEL', 'llama3.2:1b')
        
        # Initialize semantic search if requested
        self.semantic_available = False
        self.embedding_model = None
        self.faq_embeddings = None
        
        if self.use_semantic_search:
            try:
                from sentence_transformers import SentenceTransformer
                
                # Check if model exists locally in the project folder
                local_model_path = Path(__file__).resolve().parent.parent / 'models' / 'all-MiniLM-L6-v2'
                
                if local_model_path.exists():
                    print(f"Loading local SentenceTransformer from: {local_model_path}...")
                    self.embedding_model = SentenceTransformer(str(local_model_path))
                    print("Local SentenceTransformer loaded successfully (offline mode).")
                else:
                    print("Downloading SentenceTransformer('all-MiniLM-L6-v2') from Hugging Face...")
                    self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
                    print("Saving model locally for offline distribution...")
                    local_model_path.parent.mkdir(parents=True, exist_ok=True)
                    self.embedding_model.save(str(local_model_path))
                    print(f"Model saved successfully to: {local_model_path}")
                
                self.semantic_available = True
            except Exception as e:
                print(f"Failed to load sentence-transformers: {e}. Falling back to TF-IDF.")
                self.use_semantic_search = False
                
        # Probe local Ollama LLM
        self.llm_ready = self._check_ollama_status()
        
        self.vectorizer = None
        self.faq_vectors = None
        self._build_vectors()
        
    def _check_ollama_status(self):
        """Check if local Ollama service is running and has the requested LLM model"""
        if not self.use_ollama_llm:
            return False
        try:
            import urllib.request
            req = urllib.request.Request(f"{self.ollama_base_url}/api/tags")
            with urllib.request.urlopen(req, timeout=2.0) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    models = [m['name'] for m in data.get('models', [])]
                    
                    # Exact or partial match check for model
                    model_found = False
                    for m in models:
                        if self.ollama_llm_model in m or m in self.ollama_llm_model:
                            model_found = True
                            # Sync the model name with what's actually installed
                            self.ollama_llm_model = m
                            break
                    if not model_found:
                        print(f"Ollama is running, but model '{self.ollama_llm_model}' is not pulled. Installed models: {models}")
                        return False
                    print(f"Ollama LLM '{self.ollama_llm_model}' is ready for conversational RAG answering.")
                    return True
        except Exception as e:
            print(f"Ollama LLM is unavailable: {e}")
        return False
        
    def _load_faqs(self, faqs_path):
        """
        Load FAQs from JSON file
        
        Args:
            faqs_path (str): Path to FAQ JSON file
            
        Returns:
            list: List of FAQ dictionaries
        """
        path = Path(faqs_path)
        if not path.is_absolute():
            candidates = [
                Path(__file__).resolve().parent.parent / path,
                Path(__file__).resolve().parent / path,
                Path.cwd() / path,
            ]
            for candidate in candidates:
                if candidate.exists():
                    path = candidate
                    break
            else:
                path = candidates[0]

        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('faqs', [])
            
    def _build_vectors(self):
        """Build representations for FAQ questions (Semantic or TF-IDF)"""
        if not self.faqs:
            raise ValueError("No FAQs loaded")

        if self.use_semantic_search and self.semantic_available and self.embedding_model is not None:
            print("Generating semantic vector embeddings for all FAQ questions...")
            questions = [faq['question'] for faq in self.faqs]
            self.faq_embeddings = self.embedding_model.encode(questions, convert_to_numpy=True)
            print(f"Generated embeddings for {len(questions)} FAQ questions.")
        elif SKLEARN_AVAILABLE and TfidfVectorizer is not None:
            print("Initializing fallback TF-IDF vectorizer...")
            questions = [faq['question'] for faq in self.faqs]
            self.vectorizer = TfidfVectorizer(lowercase=True, stop_words='english')
            self.faq_vectors = self.vectorizer.fit_transform(questions)
        else:
            self.vectorizer = None
            self.faq_vectors = None
            
    def _calculate_semantic_similarities(self, user_question):
        """Calculate cosine similarities between user question and FAQ embeddings using numpy"""
        if self.faq_embeddings is None or np is None:
            return None
        
        query_embedding = self.embedding_model.encode([user_question], convert_to_numpy=True)[0]
        similarities = []
        for faq_emb in self.faq_embeddings:
            dot_product = np.dot(query_embedding, faq_emb)
            norm_q = np.linalg.norm(query_embedding)
            norm_f = np.linalg.norm(faq_emb)
            sim = float(dot_product / (norm_q * norm_f)) if norm_q > 0 and norm_f > 0 else 0.0
            similarities.append(sim)
        return np.array(similarities)

    def _generate_rag_response(self, user_question, faq_question, faq_answer):
        """Call Ollama LLM to formulate a conversational response based on FAQ context"""
        prompt = (
            "You are a helpful and polite customer support assistant for a delivery company. "
            "Answer the user's question accurately using ONLY the provided FAQ context. "
            "Keep your answer brief, warm, and professional. If the FAQ context doesn't have the answer, "
            "politely say so.\n\n"
            f"FAQ Context:\n"
            f"Question: {faq_question}\n"
            f"Answer: {faq_answer}\n\n"
            f"User Question: {user_question}\n\n"
            "Response:"
        )
        try:
            import urllib.request
            data = json.dumps({
                "model": self.ollama_llm_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3
                }
            }).encode('utf-8')
            req = urllib.request.Request(
                f"{self.ollama_base_url}/api/generate",
                data=data,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=15.0) as response:
                res_data = json.loads(response.read().decode('utf-8'))
                return res_data.get("response", "").strip()
        except Exception as e:
            print(f"Error calling local Ollama LLM: {e}")
        return None

    def _keyword_match(self, user_question):
        """Simple keyword-based fallback for low-confidence vector matches."""
        user_text = self.preprocessor.preprocess_to_string(user_question).lower()
        best_score = -1.0
        best_faq = None

        for faq in self.faqs:
            faq_text = self.preprocessor.preprocess_to_string(faq['question'] + ' ' + faq['answer']).lower()
            overlap = sum(1 for token in user_text.split() if token in faq_text.split())
            score = overlap / max(1, len(user_text.split()))

            # Boost scores for specific key matching phrases
            if 'hours' in user_text and 'hours' in faq_text:
                score = 0.75
            elif 'open' in user_text and 'open' in faq_text:
                score = 0.75
            elif 'shipping' in user_text and 'shipping' in faq_text:
                score = 0.7
            elif 'return' in user_text and 'return' in faq_text:
                score = 0.7
            elif 'payment' in user_text and 'payment' in faq_text:
                score = 0.7
            elif 'track' in user_text and 'track' in faq_text:
                score = 0.7
            elif 'order' in user_text and 'order' in faq_text:
                score = 0.7
            elif 'password' in user_text and 'password' in faq_text:
                score = 0.7
            elif 'loyalty' in user_text and 'loyalty' in faq_text:
                score = 0.7
            elif 'cancel' in user_text and 'cancel' in faq_text:
                score = 0.7

            if score > best_score:
                best_score = score
                best_faq = faq

        return best_faq, best_score

    def _check_conversational_intents(self, user_question):
        cleaned = user_question.strip().lower().strip('?').strip('!').strip('.')
        
        # 1. Greetings
        greetings = {
            'hi', 'hello', 'hey', 'good morning', 'good evening', 'good afternoon', 
            'howdy', 'hola', 'hi there', 'hello there', 'greetings', 'yo'
        }
        if cleaned in greetings:
            return {
                'success': True,
                'question': user_question,
                'answer': "Hello! I am your FAQ assistant. How can I help you with your order or delivery questions today?",
                'faq_id': -1,
                'similarity_score': 1.0,
                'mode': 'greeting_intent'
            }
            
        # 2. Thanks / Closings
        thanks = {
            'thanks', 'thank you', 'thank you so much', 'thanks for helping', 
            'thanks for help', 'very good', 'you are the best', 'you are very best', 
            'awesome', 'perfect', 'thanks a lot', 'appreciate it'
        }
        if cleaned in thanks or any(t in cleaned for t in ['thank you', 'thanks for help']):
            return {
                'success': True,
                'question': user_question,
                'answer': "You're very welcome! I'm happy to help. Let me know if you need anything else!",
                'faq_id': -2,
                'similarity_score': 1.0,
                'mode': 'thanks_intent'
            }
            
        # 3. Mid-conversation acknowledgements
        acknowledgements = {
            'yes', 'ok', 'okay', 'sure', 'continue', 'go ahead', 'yep', 'yeah'
        }
        if cleaned in acknowledgements:
            return {
                'success': True,
                'question': user_question,
                'answer': "Great! What else can I help you with? Feel free to ask another question.",
                'faq_id': -3,
                'similarity_score': 1.0,
                'mode': 'ack_intent'
            }
            
        # 4. Help
        help_phrases = {
            'help', 'options', 'what can you do', 'menu', 'commands', 'info'
        }
        if cleaned in help_phrases:
            return {
                'success': True,
                'question': user_question,
                'answer': "I can answer questions about shipping speeds, tracking orders, delivery delays, missing items, damaged packages, and customs duties. Just type your question or browse all FAQs!",
                'faq_id': -4,
                'similarity_score': 1.0,
                'mode': 'help_intent'
            }
            
        return None

    def find_best_match(self, user_question):
        """
        Find the best matching FAQ for user question using semantic embeddings, falling back to TF-IDF.
        
        Args:
            user_question (str): User's question
            
        Returns:
            dict: Matching FAQ details (may contain RAG response)
        """
        if not self.faqs:
            return {
                'success': False,
                'message': "No FAQs loaded in the database.",
                'similarity_score': 0.0
            }

        # Check conversational intents (greetings, thanks, acknowledgements, help)
        intent_result = self._check_conversational_intents(user_question)
        if intent_result is not None:
            return intent_result

        # --- 1. LOCAL SEMANTIC SEARCH MODE ---
        if self.use_semantic_search and self.faq_embeddings is not None and np is not None:
            similarities = self._calculate_semantic_similarities(user_question)
            if similarities is not None:
                best_idx = np.argmax(similarities)
                best_score = float(similarities[best_idx])

                if best_score >= self.threshold:
                    faq = self.faqs[best_idx]
                    
                    # Run conversational RAG if Ollama is ready
                    if self.llm_ready:
                        rag_answer = self._generate_rag_response(user_question, faq['question'], faq['answer'])
                        if rag_answer:
                            return {
                                'success': True,
                                'question': faq['question'],
                                'answer': rag_answer,
                                'static_answer': faq['answer'],
                                'faq_id': faq['id'],
                                'similarity_score': best_score,
                                'mode': 'semantic_rag'
                            }
                    
                    # Otherwise, return static answer
                    return {
                        'success': True,
                        'question': faq['question'],
                        'answer': faq['answer'],
                        'faq_id': faq['id'],
                        'similarity_score': best_score,
                        'mode': 'semantic_only'
                    }

                # Try keyword overlap matching as fallback
                fallback_faq, fallback_score = self._keyword_match(user_question)
                if fallback_faq is not None and fallback_score >= 0.5:
                    if self.llm_ready:
                        rag_answer = self._generate_rag_response(user_question, fallback_faq['question'], fallback_faq['answer'])
                        if rag_answer:
                            return {
                                'success': True,
                                'question': fallback_faq['question'],
                                'answer': rag_answer,
                                'static_answer': fallback_faq['answer'],
                                'faq_id': fallback_faq['id'],
                                'similarity_score': fallback_score,
                                'mode': 'keyword_rag'
                            }
                    return {
                        'success': True,
                        'question': fallback_faq['question'],
                        'answer': fallback_faq['answer'],
                        'faq_id': fallback_faq['id'],
                        'similarity_score': fallback_score,
                        'mode': 'keyword_only'
                    }

                return {
                    'success': False,
                    'message': "I'm not sure about your question. Please rephrase it or try another question.",
                    'similarity_score': best_score,
                    'mode': 'semantic_failed'
                }

        # --- 2. LEGACY TF-IDF / KEYWORD MODE ---
        if self.vectorizer is not None and self.faq_vectors is not None and np is not None and cosine_similarity is not None:
            user_vector = self.vectorizer.transform([user_question])
            similarities = cosine_similarity(user_vector, self.faq_vectors)[0]
            best_idx = np.argmax(similarities)
            best_score = float(similarities[best_idx])

            if best_score >= self.threshold:
                faq = self.faqs[best_idx]
                return {
                    'success': True,
                    'question': faq['question'],
                    'answer': faq['answer'],
                    'faq_id': faq['id'],
                    'similarity_score': best_score,
                    'mode': 'tfidf_only'
                }

        # Complete fallback to keyword count overlap
        fallback_faq, fallback_score = self._keyword_match(user_question)
        if fallback_faq is not None and fallback_score >= 0.5:
            return {
                'success': True,
                'question': fallback_faq['question'],
                'answer': fallback_faq['answer'],
                'faq_id': fallback_faq['id'],
                'similarity_score': fallback_score,
                'mode': 'keyword_only'
            }

        return {
            'success': False,
            'message': "I'm not sure about your question. Please rephrase it or try another question.",
            'similarity_score': fallback_score,
            'mode': 'failed'
        }
    
    def find_top_matches(self, user_question, top_k=3):
        """
        Find top K matching FAQs for user question.
        
        Args:
            user_question (str): User's question
            top_k (int): Number of top matches to return
            
        Returns:
            list: List of matching FAQs with similarity scores
        """
        if not self.faqs:
            return []

        # --- 1. LOCAL SEMANTIC SEARCH MODE ---
        if self.use_semantic_search and self.faq_embeddings is not None and np is not None:
            similarities = self._calculate_semantic_similarities(user_question)
            if similarities is not None:
                top_indices = np.argsort(similarities)[-top_k:][::-1]
                matches = []
                for idx in top_indices:
                    score = similarities[idx]
                    if score >= self.threshold:
                        faq = self.faqs[idx]
                        matches.append({
                            'question': faq['question'],
                            'answer': faq['answer'],
                            'faq_id': faq['id'],
                            'similarity_score': float(score)
                        })
                return matches

        # --- 2. LEGACY TF-IDF MODE ---
        if self.vectorizer is not None and self.faq_vectors is not None and np is not None and cosine_similarity is not None:
            user_vector = self.vectorizer.transform([user_question])
            similarities = cosine_similarity(user_vector, self.faq_vectors)[0]
            top_indices = np.argsort(similarities)[-top_k:][::-1]

            matches = []
            for idx in top_indices:
                score = similarities[idx]
                if score >= self.threshold:
                    faq = self.faqs[idx]
                    matches.append({
                        'question': faq['question'],
                        'answer': faq['answer'],
                        'faq_id': faq['id'],
                        'similarity_score': float(score)
                    })
            return matches

        # Keyword matching fallback list
        user_text = self.preprocessor.preprocess_to_string(user_question).lower()
        scored_matches = []
        for faq in self.faqs:
            faq_text = self.preprocessor.preprocess_to_string(faq['question'] + ' ' + faq['answer']).lower()
            overlap = sum(1 for token in user_text.split() if token in faq_text.split())
            score = overlap / max(1, len(user_text.split()))
            if score >= self.threshold:
                scored_matches.append((score, faq))

        scored_matches.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                'question': faq['question'],
                'answer': faq['answer'],
                'faq_id': faq['id'],
                'similarity_score': float(score)
            }
            for score, faq in scored_matches[:top_k]
        ]
    
    def get_all_faqs(self):
        """Get all loaded FAQ entries"""
        return self.faqs

    def reload_faqs(self):
        """Reload FAQs from JSON file and rebuild embeddings/vectors"""
        self.faqs = self._load_faqs(self.faqs_path)
        self._build_vectors()
        print(f"Reloaded FAQ database. Loaded {len(self.faqs)} FAQs.")
