import { useCallback, useEffect, useRef, useState } from 'react';
import { aiApi, api, errorMessage } from '../api/client';
import PageHeader from '../components/PageHeader';
import { useI18n } from '../i18n/I18nContext';
import './chat.css';

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const speechSynthesis = window.speechSynthesis;

function MicIcon({ active }) {
  return (
    <svg className={`mic-icon ${active ? 'mic-active' : ''}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
      <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
      <line x1="12" y1="19" x2="12" y2="23" />
      <line x1="8" y1="23" x2="16" y2="23" />
    </svg>
  );
}

function SpeakerIcon({ active }) {
  return (
    <svg className={`speaker-icon ${active ? 'speaker-active' : ''}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
      {active && (
        <>
          <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
          <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
        </>
      )}
    </svg>
  );
}

function SparkleIcon() {
  return (
    <svg className="sparkle-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M12 2.75c.62 4.96 3.29 7.62 8.25 8.25-4.96.62-7.63 3.29-8.25 8.25C11.38 14.29 8.71 11.62 3.75 11 8.71 10.37 11.38 7.71 12 2.75Z" strokeLinejoin="round" />
      <path d="M19 3.5c.16 1.29.86 1.99 2.15 2.15C19.86 5.81 19.16 6.51 19 7.8c-.16-1.29-.86-1.99-2.15-2.15C18.14 5.49 18.84 4.79 19 3.5Z" fill="currentColor" />
    </svg>
  );
}

function SendIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <line x1="22" y1="2" x2="11" y2="13" />
      <polygon points="22 2 15 22 11 13 2 9 22 2" />
    </svg>
  );
}

const STORAGE_KEY = 'tawjeeh_chat_conversations';

function loadConversations() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : [];
  } catch {
    return [];
  }
}

function saveConversations(conversations) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations));
  } catch {
    // Storage full or unavailable
  }
}

export default function ChatPage() {
  const { t, lang } = useI18n();
  const [conversations, setConversations] = useState(loadConversations);
  const [messages, setMessages] = useState(() => loadConversations()[0]?.messages || []);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [conversationId, setConversationId] = useState(() => loadConversations()[0]?.id || null);
  const [aiHealth, setAiHealth] = useState(null);
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [speechSupported, setSpeechSupported] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const messagesEndRef = useRef(null);
  const recognitionRef = useRef(null);
  const inputRef = useRef(null);

  // Save conversations when messages change
  useEffect(() => {
    if (messages.length > 0 && conversationId) {
      const newConv = {
        id: conversationId,
        messages,
        title: messages[0]?.content?.slice(0, 50) || 'New chat',
        updatedAt: new Date().toISOString(),
      };

      setConversations(prev => {
        const existing = prev.findIndex(c => c.id === conversationId);
        let updated;
        if (existing >= 0) {
          updated = [...prev];
          updated[existing] = newConv;
        } else {
          updated = [newConv, ...prev].slice(0, 20); // Keep max 20 conversations
        }
        saveConversations(updated);
        return updated;
      });
    }
  }, [messages, conversationId]);

  useEffect(() => {
    setSpeechSupported(!!SpeechRecognition && !!speechSynthesis);
  }, []);

  useEffect(() => {
    api.get('/chat/health')
      .then((response) => setAiHealth(response.data))
      .catch(() => setAiHealth({ ai_available: false, ai_status: 'error' }));
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const speak = useCallback((text) => {
    if (!speechSynthesis || !voiceEnabled) return;

    speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang === 'fr' ? 'fr-FR' : 'en-US';
    utterance.rate = 1.0;
    utterance.pitch = 1.0;

    utterance.onstart = () => setIsSpeaking(true);
    utterance.onend = () => setIsSpeaking(false);
    utterance.onerror = () => setIsSpeaking(false);

    speechSynthesis.speak(utterance);
  }, [lang, voiceEnabled]);

  const stopSpeaking = useCallback(() => {
    if (speechSynthesis) {
      speechSynthesis.cancel();
      setIsSpeaking(false);
    }
  }, []);

  const startListening = useCallback(() => {
    if (!SpeechRecognition || isListening) return;

    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = lang === 'fr' ? 'fr-FR' : 'en-US';

    recognition.onstart = () => {
      setIsListening(true);
      stopSpeaking();
    };

    recognition.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((result) => result[0].transcript)
        .join('');
      setInput(transcript);
    };

    recognition.onend = () => {
      setIsListening(false);
    };

    recognition.onerror = (event) => {
      console.error('Speech recognition error:', event.error);
      setIsListening(false);
      if (event.error === 'not-allowed') {
        setError(t('chat.micPermissionDenied'));
      }
    };

    recognitionRef.current = recognition;
    recognition.start();
  }, [lang, isListening, stopSpeaking, t]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListening(false);
    }
  }, []);

  const sendMessage = useCallback(async (content) => {
    if (!content.trim() || loading) return;

    const userMessage = { role: 'user', content: content.trim() };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setLoading(true);
    setError('');

    try {
      const payload = {
        messages: [...messages, userMessage].map((m) => ({ role: m.role, content: m.content })),
        conversation_id: conversationId,
      };

      const response = await aiApi.post('/chat', payload);
      const data = response.data;

      setConversationId(data.conversation_id);
      const assistantMessage = { role: 'assistant', content: data.message, source: data.source };
      setMessages((prev) => [...prev, assistantMessage]);

      if (voiceEnabled && data.source === 'ai') {
        speak(data.message);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  }, [loading, messages, conversationId, voiceEnabled, speak]);

  const handleSubmit = (event) => {
    event.preventDefault();
    sendMessage(input);
  };

  const handleKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      sendMessage(input);
    }
  };

  const clearChat = () => {
    // Start a new conversation (don't clear old ones)
    setMessages([]);
    setConversationId(crypto.randomUUID());
    setError('');
    stopSpeaking();
  };

  const loadConversation = (conv) => {
    setMessages(conv.messages || []);
    setConversationId(conv.id);
    setShowHistory(false);
    setError('');
  };

  const deleteConversation = (convId, e) => {
    e.stopPropagation();
    setConversations(prev => {
      const updated = prev.filter(c => c.id !== convId);
      saveConversations(updated);
      return updated;
    });
    if (conversationId === convId) {
      clearChat();
    }
  };

  const suggestedPrompts = [
    { label: t('chat.suggestHelp'), prompt: t('chat.promptHelp') },
    { label: t('chat.suggestLeads'), prompt: t('chat.promptLeads') },
    { label: t('chat.suggestServices'), prompt: t('chat.promptServices') },
  ];

  return (
    <div className="page chat-page">
      <PageHeader
        eyebrow={t('chat.eyebrow')}
        title={t('chat.title')}
        subtitle={t('chat.subtitle')}
        actions={
          <div className="chat-header-actions">
            {conversations.length > 0 && (
              <button
                type="button"
                className={`button button-icon ${showHistory ? 'button-active' : 'button-ghost'}`}
                onClick={() => setShowHistory(!showHistory)}
                title={t('chat.history') || 'History'}
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="20" height="20">
                  <circle cx="12" cy="12" r="10" />
                  <polyline points="12 6 12 12 16 14" />
                </svg>
              </button>
            )}
            {speechSupported && (
              <button
                type="button"
                className={`button button-icon ${voiceEnabled ? 'button-active' : 'button-ghost'}`}
                onClick={() => setVoiceEnabled(!voiceEnabled)}
                title={voiceEnabled ? t('chat.voiceOn') : t('chat.voiceOff')}
              >
                <SpeakerIcon active={voiceEnabled} />
              </button>
            )}
            <button type="button" className="button button-secondary" onClick={clearChat}>
              {t('chat.newConversation')}
            </button>
          </div>
        }
      />

      {showHistory && conversations.length > 0 && (
        <div className="chat-history-panel">
          <h3>{t('chat.history') || 'Conversation History'}</h3>
          <div className="chat-history-list">
            {conversations.map((conv) => (
              <div
                key={conv.id}
                className={`chat-history-item ${conv.id === conversationId ? 'active' : ''}`}
                onClick={() => loadConversation(conv)}
              >
                <div className="chat-history-title">{conv.title || 'Untitled'}</div>
                <div className="chat-history-meta">
                  {conv.messages?.length || 0} messages
                  {conv.updatedAt && ` • ${new Date(conv.updatedAt).toLocaleDateString()}`}
                </div>
                <button
                  type="button"
                  className="chat-history-delete"
                  onClick={(e) => deleteConversation(conv.id, e)}
                  title="Delete"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {aiHealth && !aiHealth.ai_available && (
        <div className="alert alert-warning chat-alert">
          <SparkleIcon />
          <div>
            <strong>{t('chat.aiUnavailable')}</strong>
            <p>{aiHealth.ai_error || t('chat.aiUnavailableDesc')}</p>
          </div>
        </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      <div className="chat-container">
        <div className="chat-messages">
          {messages.length === 0 ? (
            <div className="chat-empty">
              <SparkleIcon />
              <h2>{t('chat.welcome')}</h2>
              <p>{t('chat.welcomeDesc')}</p>
              <div className="chat-suggestions">
                {suggestedPrompts.map((item) => (
                  <button
                    key={item.label}
                    type="button"
                    className="chat-suggestion"
                    onClick={() => sendMessage(item.prompt)}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <>
              {messages.map((message, index) => (
                <div
                  key={`${message.role}-${index}`}
                  className={`chat-message chat-message-${message.role}`}
                >
                  <div className="chat-message-avatar">
                    {message.role === 'user' ? '👤' : <SparkleIcon />}
                  </div>
                  <div className="chat-message-content">
                    <div className="chat-message-text">{message.content}</div>
                    {message.source === 'fallback' && (
                      <small className="chat-message-fallback">{t('chat.fallbackMode')}</small>
                    )}
                    {message.role === 'assistant' && speechSupported && voiceEnabled && (
                      <button
                        type="button"
                        className="chat-speak-button"
                        onClick={() => (isSpeaking ? stopSpeaking() : speak(message.content))}
                        title={isSpeaking ? t('chat.stopSpeaking') : t('chat.readAloud')}
                      >
                        <SpeakerIcon active={isSpeaking} />
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {loading && (
                <div className="chat-message chat-message-assistant chat-message-loading">
                  <div className="chat-message-avatar"><SparkleIcon /></div>
                  <div className="chat-message-content">
                    <div className="chat-typing">
                      <span /><span /><span />
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        <form className="chat-input-form" onSubmit={handleSubmit}>
          <div className="chat-input-container">
            <textarea
              ref={inputRef}
              className="chat-input"
              placeholder={isListening ? t('chat.listening') : t('chat.placeholder')}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={loading}
              rows={1}
            />
            <div className="chat-input-actions">
              {speechSupported && (
                <button
                  type="button"
                  className={`chat-mic-button ${isListening ? 'listening' : ''}`}
                  onClick={isListening ? stopListening : startListening}
                  disabled={loading}
                  title={isListening ? t('chat.stopListening') : t('chat.startListening')}
                >
                  <MicIcon active={isListening} />
                </button>
              )}
              <button
                type="submit"
                className="chat-send-button"
                disabled={loading || !input.trim()}
                title={t('chat.send')}
              >
                <SendIcon />
              </button>
            </div>
          </div>
          <small className="chat-disclaimer">{t('chat.disclaimer')}</small>
        </form>
      </div>
    </div>
  );
}
