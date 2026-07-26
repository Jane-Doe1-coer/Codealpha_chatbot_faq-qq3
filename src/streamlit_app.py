# Import torch first on Windows to avoid DLL conflicts with numpy/pandas
try:
    import torch
except ImportError:
    pass

import streamlit as st
import pandas as pd
from faq_matcher import FAQMatcher
from datetime import datetime
import json

# Page configuration
st.set_page_config(
    page_title="FAQ Chatbot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
    <style>
    .main-title {
        text-align: center;
        color: #1f77b4;
        margin-bottom: 30px;
    }
    .faq-box {
        background-color: #f0f2f6;
        padding: 15px;
        border-radius: 10px;
        margin: 10px 0;
    }
    .answer-box {
        background-color: #e8f4f8;
        padding: 15px;
        border-left: 4px solid #1f77b4;
        border-radius: 5px;
        margin: 10px 0;
    }
    .similarity-score {
        font-size: 0.85em;
        color: #666;
    }
    </style>
""", unsafe_allow_html=True)

# Initialize session state
if 'matcher' not in st.session_state:
    try:
        st.session_state.matcher = FAQMatcher(
            faqs_path='../data/faqs.json',
            threshold=0.3
        )
    except Exception as e:
        st.error(f"Error loading FAQs: {str(e)}")
        st.stop()

if 'conversation' not in st.session_state:
    st.session_state.conversation = []

if 'threshold' not in st.session_state:
    st.session_state.threshold = 0.3

# Main content
st.markdown("<h1 class='main-title'>🤖 FAQ Chatbot</h1>", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.header("⚙️ Settings")
    
    threshold = st.slider(
        "Similarity Threshold",
        min_value=0.0,
        max_value=1.0,
        value=st.session_state.threshold,
        step=0.05,
        help="Minimum similarity score to return an answer (0-1)"
    )
    
    if threshold != st.session_state.threshold:
        st.session_state.threshold = threshold
        st.session_state.matcher = FAQMatcher(
            faqs_path='../data/faqs.json',
            threshold=threshold
        )
    
    st.markdown("---")
    
    if st.button("🗑️ Clear Chat History", key="clear_history"):
        st.session_state.conversation = []
        st.rerun()
    
    st.markdown("---")
    st.markdown("### 📖 Help")
    st.info(
        "Type your question in the chat box below. The chatbot will find "
        "the most relevant FAQ and display the answer. "
        "If the match confidence is low, suggestions will be shown."
    )

# Main area - Tabs
tab1, tab2, tab3 = st.tabs(["💬 Chat", "📚 Browse FAQs", "📊 Analytics"])

with tab1:
    st.subheader("Ask a Question")
    
    # Display conversation history
    if st.session_state.conversation:
        st.markdown("### Conversation History")
        for msg in st.session_state.conversation:
            if msg['type'] == 'user':
                st.markdown(f"**You:** {msg['content']}")
            else:
                if msg['result']['success']:
                    st.markdown(f"**Bot:** {msg['result']['answer']}")
                    col1, col2 = st.columns([1, 4])
                    with col1:
                        st.metric("Relevance", f"{msg['result']['similarity_score']:.1%}")
                    with col2:
                        st.caption(f"FAQ #{msg['result']['faq_id']}: {msg['result']['question']}")
                else:
                    st.warning(msg['result']['message'])
                    st.caption(f"Similarity: {msg['result']['similarity_score']:.1%}")
            st.markdown("---")
    
    # User input
    user_question = st.text_input(
        "Enter your question:",
        placeholder="e.g., How long does shipping take?",
        key="user_input"
    )
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🔍 Ask Question", type="primary"):
            if user_question.strip():
                # Get response
                result = st.session_state.matcher.find_best_match(user_question)
                
                # Store in history
                st.session_state.conversation.append({
                    'timestamp': datetime.now(),
                    'type': 'user',
                    'content': user_question
                })
                st.session_state.conversation.append({
                    'timestamp': datetime.now(),
                    'type': 'bot',
                    'result': result
                })
                
                # Clear input
                st.rerun()
    
    with col2:
        if st.button("💡 Get Suggestions"):
            if user_question.strip():
                suggestions = st.session_state.matcher.find_top_matches(
                    user_question,
                    top_k=3
                )
                
                if suggestions:
                    st.markdown("### Top Matches:")
                    for i, match in enumerate(suggestions, 1):
                        with st.expander(f"{i}. {match['question']} ({match['similarity_score']:.1%})"):
                            st.markdown(f"**Answer:** {match['answer']}")
                            st.caption(f"FAQ #{match['faq_id']}")
                else:
                    st.info("No matches found. Try adjusting the similarity threshold.")


with tab2:
    st.subheader("All FAQs")
    
    faqs = st.session_state.matcher.get_all_faqs()
    
    # Display FAQs
    for faq in faqs:
        with st.expander(f"**Q #{faq['id']}:** {faq['question']}", expanded=False):
            st.markdown(f"**Answer:** {faq['answer']}")
    
    # FAQs as table
    st.markdown("### FAQs Table")
    faq_data = []
    for faq in faqs:
        faq_data.append({
            'ID': faq['id'],
            'Question': faq['question'],
            'Answer': faq['answer']
        })
    
    df = pd.DataFrame(faq_data)
    st.dataframe(df, use_container_width=True, hide_index=True)


with tab3:
    st.subheader("Chat Analytics")
    
    if st.session_state.conversation:
        # Statistics
        user_msgs = [m for m in st.session_state.conversation if m['type'] == 'user']
        bot_msgs = [m for m in st.session_state.conversation if m['type'] == 'bot']
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Total Questions", len(user_msgs))
        
        with col2:
            st.metric("Bot Responses", len(bot_msgs))
        
        with col3:
            avg_relevance = sum([
                m['result']['similarity_score'] 
                for m in bot_msgs if m['result']['success']
            ]) / max(1, len([m for m in bot_msgs if m['result']['success']]))
            st.metric("Avg Relevance", f"{avg_relevance:.1%}")
        
        # Similarity score distribution
        st.markdown("### Similarity Scores Distribution")
        scores = [m['result']['similarity_score'] for m in bot_msgs]
        
        if scores:
            chart_data = pd.DataFrame({
                'Score': scores,
                'Count': [1] * len(scores)
            })
            
            st.bar_chart(chart_data.set_index('Score'))
        
        # Recent questions
        st.markdown("### Recent Questions")
        recent_questions = [m['content'] for m in user_msgs[-5:]]
        for i, q in enumerate(recent_questions, 1):
            st.write(f"{i}. {q}")
    
    else:
        st.info("No chat history yet. Start asking questions to see analytics!")


# Footer
st.markdown("---")
st.markdown(
    "<p style='text-align: center; color: gray; font-size: 0.85em;'>"
    "FAQ Chatbot v1.0 | Powered by NLP & Machine Learning"
    "</p>",
    unsafe_allow_html=True
)
