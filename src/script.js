// ============ CONSTANTS ============
const API_BASE_URL = window.location.origin + '/api';
let chatHistory = [];
let allFAQs = [];
let sessionStartTime = Date.now();
let relevanceScores = [];
let matchedCount = 0;

// ============ INITIALIZATION ============
document.addEventListener('DOMContentLoaded', () => {
    loadFAQs();
    setupEventListeners();
    restoreSettings();
    startSessionTimer();
    updateAnalytics();
});

// ============ EVENT LISTENERS ============
function setupEventListeners() {
    document.getElementById('userInput').addEventListener('keypress', handleKeyPress);
}

function handleKeyPress(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

// ============ TAB SWITCHING ============
function switchTab(tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });

    // Remove active class from all nav links
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
    });

    // Show selected tab
    document.getElementById(tabName).classList.add('active');

    // Add active class to clicked nav link
    event.target.classList.add('active');

    // Load data for specific tabs
    if (tabName === 'browse') {
        loadFAQList();
    } else if (tabName === 'analytics') {
        updateAnalytics();
    }
}

// ============ CHAT FUNCTIONALITY ============
async function sendMessage() {
    const input = document.getElementById('userInput');
    const question = input.value.trim();

    if (!question) return;

    // Add user message to chat
    addMessage('user', question);
    input.value = '';

    // Show loading state
    showLoadingSpinner(true);

    try {
        // Call API to get answer
        const response = await fetch(`${API_BASE_URL}/ask`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question: question })
        });

        let data = {};
        try {
            data = await response.json();
        } catch (parseError) {
            data = { success: false, message: 'The server returned an invalid response.' };
        }
        showLoadingSpinner(false);

        if (!response.ok && !data.success) {
            throw new Error(data.error || data.message || 'Unable to reach the FAQ service.');
        }

        if (data.success) {
            // Good match found
            const relevance = data.similarity_score;
            relevanceScores.push(relevance);
            matchedCount++;

            let botMessage = data.answer;
            if (document.getElementById('showRelevanceScore').checked) {
                botMessage += `\n\n📊 Relevance: ${(relevance * 100).toFixed(0)}% (FAQ #${data.faq_id})`;
            }

            addMessage('bot', botMessage, {
                faqId: data.faq_id,
                similarity: relevance,
                matched: true
            });

            showToast(`✓ Found answer with ${(relevance * 100).toFixed(0)}% confidence`, 'success');
        } else {
            // Poor match - show suggestions
            addMessage('bot', data.message, { matched: false, similarity: data.similarity_score });

            if (document.getElementById('autoSuggest').checked) {
                // Get suggestions
                const suggestResponse = await fetch(`${API_BASE_URL}/suggest`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ question: question, top_k: 3 })
                });

                const suggestions = await suggestResponse.json();
                if (suggestions.suggestions && suggestions.suggestions.length > 0) {
                    showSuggestions(suggestions.suggestions);
                }
            }
        }

        // Store in history
        chatHistory.push({
            timestamp: new Date(),
            question: question,
            matched: data.success
        });

        // Update live readings and charts
        updateAnalytics();

    } catch (error) {
        showLoadingSpinner(false);
        console.error('Error:', error);
        const message = error.message || 'Error processing your question. Please try again.';
        addMessage('bot', `⚠️ ${message}`, { error: true });
        showToast(message, 'error');
    }
}

function addMessage(sender, text, metadata = {}) {
    const chatMessages = document.getElementById('chatMessages');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}-message`;

    const avatarDiv = document.createElement('div');
    avatarDiv.className = 'message-avatar';
    avatarDiv.innerHTML = sender === 'bot' ? '<i class="fas fa-robot"></i>' : '<i class="fas fa-user"></i>';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';

    const textP = document.createElement('p');
    textP.textContent = text;
    contentDiv.appendChild(textP);

    // Add relevance badge if applicable
    if (metadata.matched !== undefined) {
        const badge = document.createElement('div');
        badge.className = 'relevance-badge';
        if (metadata.similarity < 0.4) badge.className += ' very-low';
        else if (metadata.similarity < 0.6) badge.className += ' low';

        const percent = (metadata.similarity * 100).toFixed(0);
        badge.textContent = `Relevance: ${percent}%`;
        contentDiv.appendChild(badge);
    }

    // Add timestamp
    const timeSmall = document.createElement('small');
    timeSmall.textContent = new Date().toLocaleTimeString();
    contentDiv.appendChild(timeSmall);

    messageDiv.appendChild(avatarDiv);
    messageDiv.appendChild(contentDiv);
    chatMessages.appendChild(messageDiv);

    // Scroll to bottom
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function showSuggestions(suggestions) {
    const chatMessages = document.getElementById('chatMessages');
    const suggestionDiv = document.createElement('div');
    suggestionDiv.className = 'message bot-message';

    const avatarDiv = document.createElement('div');
    avatarDiv.className = 'message-avatar';
    avatarDiv.innerHTML = '<i class="fas fa-lightbulb"></i>';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';

    const titleP = document.createElement('p');
    titleP.textContent = '💡 Did you mean:';
    titleP.style.fontWeight = 'bold';
    contentDiv.appendChild(titleP);

    const suggestionsList = document.createElement('div');
    suggestionsList.className = 'suggestions-list';

    suggestions.forEach(sugg => {
        const suggItem = document.createElement('div');
        suggItem.className = 'suggestion-item';
        suggItem.textContent = `${sugg.question} (${(sugg.similarity_score * 100).toFixed(0)}%)`;
        suggItem.onclick = () => {
            document.getElementById('userInput').value = sugg.question;
            sendMessage();
        };
        suggestionsList.appendChild(suggItem);
    });

    contentDiv.appendChild(suggestionsList);

    const timeSmall = document.createElement('small');
    timeSmall.textContent = new Date().toLocaleTimeString();
    contentDiv.appendChild(timeSmall);

    suggestionDiv.appendChild(avatarDiv);
    suggestionDiv.appendChild(contentDiv);
    chatMessages.appendChild(suggestionDiv);

    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function suggestFAQs() {
    const input = document.getElementById('userInput');
    if (!input.value.trim()) {
        showToast('Please enter a question first', 'warning');
        return;
    }

    try {
        const response = await fetch(`${API_BASE_URL}/suggest`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question: input.value, top_k: 3 })
        });

        const data = await response.json();
        if (data.suggestions) {
            showSuggestions(data.suggestions);
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Error fetching suggestions', 'error');
    }
}

function browseRandomFAQ() {
    if (allFAQs.length === 0) {
        showToast('No FAQs available', 'warning');
        return;
    }

    const randomFAQ = allFAQs[Math.floor(Math.random() * allFAQs.length)];
    document.getElementById('userInput').value = randomFAQ.question;
    sendMessage();
}

function sendChipQuery(queryText) {
    document.getElementById('userInput').value = queryText;
    sendMessage();
}

function clearHistory() {
    if (confirm('Clear all chat messages?')) {
        document.getElementById('chatMessages').innerHTML = '';
        chatHistory = [];
        relevanceScores = [];
        matchedCount = 0;
        updateAnalytics();
        showToast('Chat history cleared', 'success');
    }
}

// ============ FAQ BROWSING ============
async function loadFAQs() {
    try {
        const response = await fetch(`${API_BASE_URL}/faqs`);
        const data = await response.json();
        allFAQs = data.faqs || [];
    } catch (error) {
        console.error('Error loading FAQs:', error);
    }
}

function loadFAQList() {
    const faqList = document.getElementById('faqList');
    faqList.innerHTML = '';

    if (allFAQs.length === 0) {
        faqList.innerHTML = '<p class="empty-state">No FAQs available</p>';
        return;
    }

    allFAQs.forEach((faq, index) => {
        const faqItem = document.createElement('div');
        faqItem.className = 'faq-item';

        const header = document.createElement('div');
        header.className = 'faq-header';
        header.onclick = () => toggleFAQ(faqItem);

        const idSpan = document.createElement('span');
        idSpan.className = 'faq-id';
        idSpan.textContent = `#${faq.id}`;

        const question = document.createElement('div');
        question.className = 'faq-question';
        question.textContent = faq.question;

        const toggle = document.createElement('button');
        toggle.className = 'faq-toggle';
        toggle.innerHTML = '<i class="fas fa-chevron-down"></i>';

        header.appendChild(idSpan);
        header.appendChild(question);
        header.appendChild(toggle);

        const content = document.createElement('div');
        content.className = 'faq-content';
        content.innerHTML = `<p>${faq.answer}</p>`;

        faqItem.appendChild(header);
        faqItem.appendChild(content);
        faqList.appendChild(faqItem);
    });
}

function toggleFAQ(element) {
    element.classList.toggle('expanded');
}

function searchFAQs() {
    const searchInput = document.getElementById('searchInput').value.toLowerCase();
    const faqItems = document.querySelectorAll('.faq-item');

    if (!searchInput) {
        faqItems.forEach(item => item.style.display = 'block');
        return;
    }

    faqItems.forEach(item => {
        const question = item.querySelector('.faq-question').textContent.toLowerCase();
        const answer = item.querySelector('.faq-content').textContent.toLowerCase();

        if (question.includes(searchInput) || answer.includes(searchInput)) {
            item.style.display = 'block';
        } else {
            item.style.display = 'none';
        }
    });
}

function clearSearch() {
    document.getElementById('searchInput').value = '';
    searchFAQs();
}

// ============ ANALYTICS ============
let relevanceChartInstance = null;
let successChartInstance = null;

function updateAnalytics() {
    // Update sidebar statistics
    const totalEl = document.getElementById('sideTotalQuestions');
    if (totalEl) totalEl.textContent = chatHistory.length;

    const matchedEl = document.getElementById('sideMatchedQuestions');
    if (matchedEl) matchedEl.textContent = matchedCount;

    const avgRelevance = relevanceScores.length > 0 
        ? (relevanceScores.reduce((a, b) => a + b, 0) / relevanceScores.length * 100).toFixed(0)
        : '0';
    const avgRelevanceEl = document.getElementById('sideAvgRelevance');
    if (avgRelevanceEl) avgRelevanceEl.textContent = avgRelevance + '%';

    // Session time
    const sessionTime = Math.floor((Date.now() - sessionStartTime) / 60000);
    const sessionTimeEl = document.getElementById('sideSessionTime');
    if (sessionTimeEl) sessionTimeEl.textContent = sessionTime + 'm';

    // Update charts
    updateCharts();
}

function updateCharts() {
    // Relevance distribution chart on sidebar
    const relevanceCtx = document.getElementById('sideRelevanceChart');
    if (relevanceCtx) {
        const histogram = createHistogram(relevanceScores);
        if (relevanceChartInstance) {
            relevanceChartInstance.destroy();
        }
        relevanceChartInstance = new Chart(relevanceCtx, {
            type: 'bar',
            data: {
                labels: histogram.labels,
                datasets: [{
                    label: 'Frequency',
                    data: histogram.data,
                    backgroundColor: 'rgba(99, 102, 241, 0.6)',
                    borderColor: 'rgba(99, 102, 241, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: { beginAtZero: true, ticks: { precision: 0 } }
                }
            }
        });
    }

    // Success rate chart on sidebar
    const successCtx = document.getElementById('sideSuccessChart');
    if (successCtx) {
        const total = chatHistory.length;
        const matched = matchedCount;
        const unmatched = total - matched;

        if (successChartInstance) {
            successChartInstance.destroy();
        }
        successChartInstance = new Chart(successCtx, {
            type: 'doughnut',
            data: {
                labels: ['Matched', 'Unmatched'],
                datasets: [{
                    data: [matched, unmatched],
                    backgroundColor: [
                        'rgba(16, 185, 129, 0.7)',
                        'rgba(239, 68, 68, 0.7)'
                    ],
                    borderColor: [
                        'rgba(16, 185, 129, 1)',
                        'rgba(239, 68, 68, 1)'
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            boxWidth: 12,
                            padding: 8
                        }
                    }
                }
            }
        });
    }
}

function createHistogram(scores) {
    const bins = [
        { label: '0-20%', min: 0, max: 0.2 },
        { label: '20-40%', min: 0.2, max: 0.4 },
        { label: '40-60%', min: 0.4, max: 0.6 },
        { label: '60-80%', min: 0.6, max: 0.8 },
        { label: '80-100%', min: 0.8, max: 1.0 }
    ];

    const data = bins.map(bin => {
        return scores.filter(s => s >= bin.min && s <= bin.max).length;
    });

    return {
        labels: bins.map(b => b.label),
        data: data
    };
}

function startSessionTimer() {
    setInterval(() => {
        updateAnalytics();
    }, 60000); // Update every minute
}

// ============ SETTINGS ============
function updateThreshold(value) {
    document.getElementById('thresholdValue').textContent = parseFloat(value).toFixed(2);
}

function saveSettings() {
    const settings = {
        threshold: parseFloat(document.getElementById('thresholdSlider').value),
        autoSuggest: document.getElementById('autoSuggest').checked,
        showRelevanceScore: document.getElementById('showRelevanceScore').checked,
        enableNotifications: document.getElementById('enableNotifications').checked
    };

    localStorage.setItem('faqChatbotSettings', JSON.stringify(settings));
    showToast('Settings saved successfully', 'success');
}

function restoreSettings() {
    const saved = localStorage.getItem('faqChatbotSettings');
    if (saved) {
        const settings = JSON.parse(saved);
        document.getElementById('thresholdSlider').value = settings.threshold || 0.3;
        document.getElementById('autoSuggest').checked = settings.autoSuggest !== false;
        document.getElementById('showRelevanceScore').checked = settings.showRelevanceScore !== false;
        document.getElementById('enableNotifications').checked = settings.enableNotifications !== false;
        updateThreshold(document.getElementById('thresholdSlider').value);
    }
}

function exportSettings() {
    const settings = {
        threshold: parseFloat(document.getElementById('thresholdSlider').value),
        autoSuggest: document.getElementById('autoSuggest').checked,
        showRelevanceScore: document.getElementById('showRelevanceScore').checked,
        enableNotifications: document.getElementById('enableNotifications').checked,
        chatHistory: chatHistory,
        sessionTime: Math.floor((Date.now() - sessionStartTime) / 1000)
    };

    const dataStr = JSON.stringify(settings, null, 2);
    const dataBlob = new Blob([dataStr], { type: 'application/json' });
    const url = URL.createObjectURL(dataBlob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `faq-chatbot-settings-${Date.now()}.json`;
    link.click();
    URL.revokeObjectURL(url);
    showToast('Settings exported', 'success');
}

// ============ THEME TOGGLE ============
function toggleTheme() {
    document.body.classList.toggle('dark-mode');
    localStorage.setItem('theme', document.body.classList.contains('dark-mode') ? 'dark' : 'light');
}

// Load saved theme
window.addEventListener('load', () => {
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme === 'dark') {
        document.body.classList.add('dark-mode');
    }
});

// ============ NOTIFICATIONS ============
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast ${type} show`;

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// ============ UTILITIES ============
function showLoadingSpinner(show) {
    const spinner = document.getElementById('loadingSpinner');
    if (show) {
        spinner.style.display = 'flex';
    } else {
        spinner.style.display = 'none';
    }
}

function closeFAQModal() {
    document.getElementById('faqModal').classList.remove('active');
}

// Handle outside click for modal
window.onclick = function(event) {
    const modal = document.getElementById('faqModal');
    if (event.target == modal) {
        modal.classList.remove('active');
    }
};

// Enable enter key for better UX
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeFAQModal();
    }
});

console.log('FAQ Chatbot UI Loaded Successfully! 🚀');
