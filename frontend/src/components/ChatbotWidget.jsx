import { useState, useRef, useEffect } from 'react';
import { aiAPI } from '../api';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

const ChatbotWidget = () => {
  const { isAuthenticated } = useAuth();
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([
    { text: "Xin chào! Tôi là trợ lý AI. Tôi có thể giúp gì cho bạn hôm nay?", sender: 'bot' }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState(() => localStorage.getItem('chatbot_session_id'));
  
  const messagesEndRef = useRef(null);
  const historyLoaded = useRef(false);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isOpen]);

  // Sync user session on login status change
  useEffect(() => {
    if (isAuthenticated) {
      aiAPI.userSession()
        .then(res => {
          const sid = res.data.session_id;
          if (sid) {
            setSessionId(sid);
            localStorage.setItem('chatbot_session_id', sid);
            historyLoaded.current = false;
          }
        })
        .catch(() => {});
    } else {
      // Sync local state if logged out
      const currentLocalId = localStorage.getItem('chatbot_session_id');
      if (!currentLocalId) {
        setSessionId(null);
        setMessages([
          { text: "Xin chào! Tôi là trợ lý AI. Tôi có thể giúp gì cho bạn hôm nay?", sender: 'bot' }
        ]);
        historyLoaded.current = false;
      }
    }
  }, [isAuthenticated]);

  // Load chat history from backend
  useEffect(() => {
    if (!isOpen) return;
    if (!sessionId) {
      setMessages([
        { text: "Xin chào! Tôi là trợ lý AI. Tôi có thể giúp gì cho bạn hôm nay?", sender: 'bot' }
      ]);
      return;
    }
    historyLoaded.current = true;

    aiAPI.chatHistory(sessionId).then(res => {
      const msgs = res.data.messages || [];
      if (msgs.length > 0) {
        const restored = msgs.map(m => ({
          text: m.content,
          sender: m.role === 'user' ? 'user' : 'bot'
        }));
        setMessages(restored);
      } else {
        setMessages([
          { text: "Xin chào! Tôi là trợ lý AI. Tôi có thể giúp gì cho bạn hôm nay?", sender: 'bot' }
        ]);
      }
    }).catch(() => {});
  }, [isOpen, sessionId]);

  const toggleChat = () => setIsOpen(!isOpen);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage = input.trim();
    setInput('');
    setMessages(prev => [...prev, { text: userMessage, sender: 'user' }]);
    setIsLoading(true);

    try {
      const payload = { query: userMessage };
      if (sessionId) {
        payload.session_id = sessionId;
      }

      const res = await aiAPI.chatbot(payload);
      
      const { response, session_id, products } = res.data;
      if (session_id) {
        setSessionId(session_id);
        localStorage.setItem('chatbot_session_id', session_id);
      }
      
      setMessages(prev => [...prev, { 
        text: response, 
        sender: 'bot',
        products: products 
      }]);
    } catch (error) {
      setMessages(prev => [...prev, { 
        text: "Xin lỗi, hiện tại tôi không thể trả lời. Vui lòng thử lại sau.", 
        sender: 'bot', 
        isError: true 
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      {/* Floating Button */}
      <button 
        onClick={toggleChat}
        style={{
          position: 'fixed',
          bottom: '30px',
          right: '30px',
          width: '60px',
          height: '60px',
          borderRadius: '50%',
          background: 'var(--accent-gradient)',
          color: 'white',
          border: 'none',
          boxShadow: '0 10px 25px rgba(0,255,136,0.4)',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 9999,
          opacity: isOpen ? 0 : 1,
          pointerEvents: isOpen ? 'none' : 'auto',
          transition: 'all 0.25s ease',
          transform: isOpen ? 'scale(0.9)' : 'scale(1)'
        }}
      >
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg>
      </button>

      {/* Chat Window */}
        <div style={{
          position: 'fixed',
          top: 0,
          right: 0,
          bottom: 0,
          width: '420px',
          maxWidth: '100vw',
          height: '100vh',
          maxHeight: '100vh',
          backgroundColor: '#1a1a2e',
        borderRadius: 0,
        boxShadow: '-16px 0 36px rgba(0,0,0,0.45)',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        zIndex: 9998,
        opacity: isOpen ? 1 : 0,
        pointerEvents: isOpen ? 'auto' : 'none',
        transform: isOpen ? 'translateX(0)' : 'translateX(24px)',
        transition: 'all 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275)',
        borderLeft: '1px solid rgba(255,255,255,0.1)'
      }}>
        {/* Header */}
        <div style={{
          padding: '20px',
          background: 'var(--accent-gradient)',
          color: 'white',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '12px'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div style={{
              width: '40px',
              height: '40px',
              borderRadius: '50%',
              backgroundColor: 'rgba(255,255,255,0.2)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              backdropFilter: 'blur(5px)'
            }}>
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 8V4H8"></path><rect x="4" y="8" width="16" height="12" rx="2"></rect><path d="M2 14h2"></path><path d="M20 14h2"></path><path d="M15 13v2"></path><path d="M9 13v2"></path></svg>
            </div>
            <div>
              <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600 }}>AI Assistant</h3>
              <span style={{ fontSize: '0.8rem', opacity: 0.9 }}>Sẵn sàng tư vấn 24/7</span>
            </div>
          </div>

          <button
            type="button"
            onClick={toggleChat}
            style={{
              width: '36px',
              height: '36px',
              borderRadius: '10px',
              border: '1px solid rgba(255,255,255,0.35)',
              background: 'rgba(10,16,38,0.18)',
              color: '#fff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer'
            }}
            aria-label="Đóng chatbot"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
          </button>
        </div>

        {/* Messages Area */}
        <div style={{
          flex: 1,
          padding: '20px',
          overflowY: 'auto',
          display: 'flex',
          flexDirection: 'column',
          gap: '16px',
          backgroundColor: '#121220'
        }}>
          {messages.map((msg, idx) => (
            <div key={idx} style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: msg.sender === 'user' ? 'flex-end' : 'flex-start'
            }}>
              <div style={{
                maxWidth: '85%',
                padding: '12px 16px',
                borderRadius: '16px',
                borderBottomRightRadius: msg.sender === 'user' ? '4px' : '16px',
                borderBottomLeftRadius: msg.sender === 'bot' ? '4px' : '16px',
                backgroundColor: msg.sender === 'user' ? 'var(--primary-color)' : '#232336',
                color: msg.isError ? '#ff6b6b' : 'white',
                fontSize: '0.95rem',
                lineHeight: '1.5',
                boxShadow: '0 4px 15px rgba(0,0,0,0.1)'
              }}>
                {msg.text}
              </div>
              
              {/* Render Product Recommendations if any */}
              {msg.products && msg.products.length > 0 && (
                <div style={{
                  marginTop: '10px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '8px',
                  width: '90%'
                }}>
                  {msg.products.map(p => (
                    <Link to={`/products/${p.id}`} key={p.id} style={{
                      textDecoration: 'none',
                      backgroundColor: '#1a1a2e',
                      border: '1px solid rgba(0, 255, 136, 0.3)',
                      borderRadius: '8px',
                      padding: '10px',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '12px',
                      transition: 'all 0.2s',
                      cursor: 'pointer'
                    }}
                    onMouseOver={e => e.currentTarget.style.borderColor = 'var(--primary-color)'}
                    onMouseOut={e => e.currentTarget.style.borderColor = 'rgba(0, 255, 136, 0.3)'}
                    >
                      <div style={{
                        width: '40px',
                        height: '40px',
                        backgroundColor: '#2a2a3e',
                        borderRadius: '6px',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        color: 'var(--text-muted)',
                        fontSize: '0.8rem'
                      }}>
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path></svg>
                      </div>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <h4 style={{ margin: 0, color: 'white', fontSize: '0.9rem', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{p.name}</h4>
                        <span style={{ color: 'var(--primary-color)', fontSize: '0.85rem', fontWeight: 600 }}>
                          {Number(p.price).toLocaleString()}đ
                        </span>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          ))}
          
          {isLoading && (
            <div style={{
              alignSelf: 'flex-start',
              backgroundColor: '#232336',
              padding: '12px 16px',
              borderRadius: '16px',
              borderBottomLeftRadius: '4px',
              display: 'flex',
              gap: '6px'
            }}>
              <span className="typing-dot"></span>
              <span className="typing-dot" style={{ animationDelay: '0.2s' }}></span>
              <span className="typing-dot" style={{ animationDelay: '0.4s' }}></span>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Area */}
        <form onSubmit={handleSend} style={{
          padding: '16px',
          backgroundColor: '#1a1a2e',
          borderTop: '1px solid rgba(255,255,255,0.05)',
          display: 'grid',
          gridTemplateColumns: '1fr 48px',
          alignItems: 'center',
          gap: '10px',
          boxSizing: 'border-box'
        }}>
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Nhập câu hỏi của bạn..."
            style={{
              width: '100%',
              padding: '12px 16px',
              borderRadius: '24px',
              border: '1px solid rgba(255,255,255,0.1)',
              backgroundColor: '#121220',
              color: 'white',
              fontSize: '0.95rem',
              minWidth: 0,
              boxSizing: 'border-box',
              outline: 'none',
              transition: 'border-color 0.2s'
            }}
            onFocus={e => e.target.style.borderColor = 'var(--primary-color)'}
            onBlur={e => e.target.style.borderColor = 'rgba(255,255,255,0.1)'}
          />
          <button 
            type="submit"
            disabled={!input.trim() || isLoading}
            style={{
              width: '48px',
              height: '48px',
              minWidth: '48px',
              padding: 0,
              margin: 0,
              borderRadius: '50%',
              border: 'none',
              background: input.trim() && !isLoading
                ? 'linear-gradient(135deg, #00e58f 0%, #00cfff 100%)'
                : '#2a2a3e',
              color: input.trim() && !isLoading ? '#0a1026' : '#96a0bf',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
              boxSizing: 'border-box',
              boxShadow: input.trim() && !isLoading ? '0 10px 22px rgba(0, 229, 143, 0.32)' : 'none',
              cursor: input.trim() && !isLoading ? 'pointer' : 'not-allowed',
              transition: 'all 0.2s'
            }}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>
          </button>
        </form>
      </div>
      
      {/* CSS for typing animation */}
      <style>{`
        .typing-dot {
          width: 8px;
          height: 8px;
          background-color: var(--text-muted);
          border-radius: 50%;
          animation: typing 1.4s infinite ease-in-out both;
        }
        @keyframes typing {
          0%, 80%, 100% { transform: scale(0); }
          40% { transform: scale(1); }
        }
      `}</style>
    </>
  );
};

export default ChatbotWidget;
