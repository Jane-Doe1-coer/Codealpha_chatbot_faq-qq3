"""
NLP Preprocessing module for FAQ text
Uses NLTK for tokenization, lowercasing, and stopword removal
"""

import re

try:
    import nltk
    from nltk.tokenize import word_tokenize
    from nltk.corpus import stopwords
    from nltk.stem import WordNetLemmatizer
    NLTK_AVAILABLE = True
except ImportError:
    nltk = None
    word_tokenize = None
    stopwords = None
    WordNetLemmatizer = None
    NLTK_AVAILABLE = False

if NLTK_AVAILABLE:
    try:
        nltk.data.find('tokenizers/punkt')
    except (LookupError, OSError):
        nltk.download('punkt')

    try:
        nltk.data.find('tokenizers/punkt_tab')
    except (LookupError, OSError):
        nltk.download('punkt_tab')

    try:
        nltk.data.find('corpora/stopwords')
    except (LookupError, OSError):
        nltk.download('stopwords')

    try:
        nltk.data.find('corpora/wordnet')
    except (LookupError, OSError):
        nltk.download('wordnet')


class TextPreprocessor:
    """Preprocess text for FAQ matching"""
    
    def __init__(self, language='english'):
        self.language = language
        if NLTK_AVAILABLE and stopwords is not None and WordNetLemmatizer is not None:
            self.stop_words = set(stopwords.words(language))
            self.lemmatizer = WordNetLemmatizer()
        else:
            self.stop_words = set()
            self.lemmatizer = None
    
    def clean_text(self, text):
        """
        Clean text by removing special characters, extra spaces, and converting to lowercase
        
        Args:
            text (str): Raw text to clean
            
        Returns:
            str: Cleaned text
        """
        # Convert to lowercase
        text = text.lower()
        
        # Remove special characters and extra whitespace
        text = re.sub(r'[^\w\s]', '', text)
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        return text
    
    def tokenize(self, text):
        """
        Tokenize text into words
        
        Args:
            text (str): Text to tokenize
            
        Returns:
            list: List of tokens
        """
        if word_tokenize is not None:
            return word_tokenize(text)
        return text.split()
    
    def remove_stopwords(self, tokens):
        """
        Remove common stopwords from tokens
        
        Args:
            tokens (list): List of tokens
            
        Returns:
            list: Tokens with stopwords removed
        """
        return [token for token in tokens if token not in self.stop_words]
    
    def lemmatize(self, tokens):
        """
        Lemmatize tokens to their base form
        
        Args:
            tokens (list): List of tokens
            
        Returns:
            list: Lemmatized tokens
        """
        if self.lemmatizer is None:
            return tokens
        return [self.lemmatizer.lemmatize(token) for token in tokens]
    
    def preprocess(self, text):
        """
        Complete preprocessing pipeline
        
        Args:
            text (str): Raw text to preprocess
            
        Returns:
            list: Preprocessed tokens
        """
        # Clean text
        cleaned = self.clean_text(text)
        
        # Tokenize
        tokens = self.tokenize(cleaned)
        
        # Remove stopwords
        tokens = self.remove_stopwords(tokens)
        
        # Lemmatize
        tokens = self.lemmatize(tokens)
        
        return tokens
    
    def preprocess_to_string(self, text):
        """
        Preprocess and return as string (useful for vectorization)
        
        Args:
            text (str): Raw text to preprocess
            
        Returns:
            str: Preprocessed text as string
        """
        tokens = self.preprocess(text)
        return ' '.join(tokens)
