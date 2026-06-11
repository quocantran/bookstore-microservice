import { useState, useRef, useEffect } from 'react';
import { aiAPI } from '../api';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

const parseInlineMarkdown = (text) => {
  if (!text) return '';
  const parts = [];
  let remaining = text;
  let keyCounter = 0;
  
  while (remaining) {
    const boldIndex = remaining.indexOf('**');
    const codeIndex = remaining.indexOf('`');
    
    if (boldIndex !== -1 && (codeIndex === -1 || boldIndex < codeIndex)) {
      if (boldIndex > 0) {
        parts.push(remaining.substring(0, boldIndex));
      }
      const rest = remaining.substring(boldIndex + 2);
      const closeIndex = rest.indexOf('**');
      if (closeIndex !== -1) {
        parts.push(<strong key={`bold-${keyCounter++}`} style={{ color: '#00e58f', fontWeight: 'bold' }}>{rest.substring(0, closeIndex)}</strong>);
        remaining = rest.substring(closeIndex + 2);
      } else {
        parts.push('**');
        remaining = rest;
      }
    } else if (codeIndex !== -1) {
      if (codeIndex > 0) {
        parts.push(remaining.substring(0, codeIndex));
      }
      const rest = remaining.substring(codeIndex + 1);
      const closeIndex = rest.indexOf('`');
      if (closeIndex !== -1) {
        parts.push(<code key={`code-${keyCounter++}`} style={{ backgroundColor: 'rgba(255,255,255,0.1)', padding: '2px 4px', borderRadius: '4px', fontFamily: 'monospace', fontSize: '0.9em', color: '#ff79c6' }}>{rest.substring(0, closeIndex)}</code>);
        remaining = rest.substring(closeIndex + 1);
      } else {
        parts.push('`');
        remaining = rest;
      }
    } else {
      parts.push(remaining);
      break;
    }
  }
  return parts;
};

const renderMarkdown = (text) => {
  if (!text) return '';
  
  const lines = text.split('\n');
  let inTable = false;
  let tableHeader = null;
  let tableRows = [];
  let inCodeBlock = false;
  let codeBlockContent = [];
  const rendered = [];
  
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    
    // Handle code blocks
    if (lines[i].trim().startsWith('```')) {
      if (!inCodeBlock) {
        inCodeBlock = true;
      } else {
        rendered.push(
          <pre key={`codeblock-${i}`} style={{ backgroundColor: '#121220', padding: '12px', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.1)', overflowX: 'auto', fontFamily: 'monospace', fontSize: '0.85rem', color: '#f8f8f2', margin: '12px 0' }}>
            <code>{codeBlockContent.join('\n')}</code>
          </pre>
        );
        inCodeBlock = false;
        codeBlockContent = [];
      }
      continue;
    }
    
    if (inCodeBlock) {
      codeBlockContent.push(lines[i]);
      continue;
    }
    
    // Handle tables
    if (line.startsWith('|') && line.endsWith('|')) {
      const cells = line.split('|').map(c => c.trim()).filter((c, idx, arr) => idx > 0 && idx < arr.length - 1);
      if (!inTable) {
        inTable = true;
        tableHeader = cells;
      } else {
        if (cells.every(c => /^:?-+:?$/.test(c))) {
          continue;
        }
        tableRows.push(cells);
      }
      continue;
    } else {
      if (inTable && tableHeader) {
        rendered.push(
          <div key={`table-${i}`} style={{ overflowX: 'auto', margin: '12px 0', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.1)', width: '100%' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem', textAlign: 'left', backgroundColor: '#16162a' }}>
              <thead>
                <tr style={{ borderBottom: '2px solid rgba(0, 255, 136, 0.4)', background: 'rgba(0, 255, 136, 0.05)' }}>
                  {tableHeader.map((h, idx) => (
                    <th key={idx} style={{ padding: '8px 12px', fontWeight: '600', color: '#00e58f' }}>{parseInlineMarkdown(h)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {tableRows.map((row, rIdx) => (
                  <tr key={rIdx} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)', backgroundColor: rIdx % 2 === 0 ? 'transparent' : 'rgba(255,255,255,0.02)' }}>
                    {row.map((cell, cIdx) => (
                      <td key={cIdx} style={{ padding: '8px 12px', color: '#e2e8f0' }}>{parseInlineMarkdown(cell)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
        inTable = false;
        tableHeader = null;
        tableRows = [];
      }
    }
    
    if (line === '---') {
      rendered.push(<hr key={`hr-${i}`} style={{ border: 'none', borderTop: '1px solid rgba(255,255,255,0.1)', margin: '16px 0' }} />);
      continue;
    }
    
    if (line.startsWith('###')) {
      rendered.push(<h4 key={`h4-${i}`} style={{ color: '#00e58f', margin: '14px 0 6px 0', fontSize: '1.05rem', fontWeight: '600' }}>{parseInlineMarkdown(line.substring(3).trim())}</h4>);
      continue;
    }
    
    if (line.startsWith('##')) {
      rendered.push(<h3 key={`h3-${i}`} style={{ color: '#00e58f', margin: '16px 0 8px 0', fontSize: '1.15rem', fontWeight: '600' }}>{parseInlineMarkdown(line.substring(2).trim())}</h3>);
      continue;
    }

    if (line.startsWith('#')) {
      rendered.push(<h2 key={`h2-${i}`} style={{ color: '#00e58f', margin: '18px 0 10px 0', fontSize: '1.25rem', fontWeight: '700' }}>{parseInlineMarkdown(line.substring(1).trim())}</h2>);
      continue;
    }
    
    if (line.startsWith('*') || line.startsWith('-')) {
      const content = line.substring(1).trim();
      rendered.push(
        <ul key={`ul-${i}`} style={{ margin: '4px 0', paddingLeft: '20px', listStyleType: 'disc' }}>
          <li style={{ color: '#e2e8f0', margin: '3px 0' }}>{parseInlineMarkdown(content)}</li>
        </ul>
      );
      continue;
    }
    
    const numMatch = line.match(/^\d+\.\s+(.*)/);
    if (numMatch) {
      const content = numMatch[1];
      rendered.push(
        <ol key={`ol-${i}`} style={{ margin: '4px 0', paddingLeft: '20px', listStyleType: 'decimal' }}>
          <li style={{ color: '#e2e8f0', margin: '3px 0' }}>{parseInlineMarkdown(content)}</li>
        </ol>
      );
      continue;
    }
    
    if (line) {
      rendered.push(<p key={`p-${i}`} style={{ margin: '8px 0', color: '#e2e8f0', minHeight: '1em' }}>{parseInlineMarkdown(line)}</p>);
    } else {
      rendered.push(<div key={`empty-${i}`} style={{ height: '8px' }} />);
    }
  }
  
  if (inTable && tableHeader) {
    rendered.push(
      <div key="table-end" style={{ overflowX: 'auto', margin: '12px 0', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.1)', width: '100%' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem', textAlign: 'left', backgroundColor: '#16162a' }}>
          <thead>
            <tr style={{ borderBottom: '2px solid rgba(0, 255, 136, 0.4)', background: 'rgba(0, 255, 136, 0.05)' }}>
              {tableHeader.map((h, idx) => (
                <th key={idx} style={{ padding: '8px 12px', fontWeight: '600', color: '#00e58f' }}>{parseInlineMarkdown(h)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {tableRows.map((row, rIdx) => (
              <tr key={rIdx} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)', backgroundColor: rIdx % 2 === 0 ? 'transparent' : 'rgba(255,255,255,0.02)' }}>
                {row.map((cell, cIdx) => (
                  <td key={cIdx} style={{ padding: '8px 12px', color: '#e2e8f0' }}>{parseInlineMarkdown(cell)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  
  return rendered;
};

const ChatbotProductCard = ({ product }) => {
  const [imgError, setImgError] = useState(false);
  const domain = product.domain || 'BOOK';
  const DOMAIN_ICONS = { BOOK: '📚', ELECTRONICS: '💻', FASHION: '👗' };
  const DOMAIN_BADGE_STYLE = {
    BOOK: { background: 'rgba(59, 130, 246, 0.15)', color: '#60a5fa' },
    ELECTRONICS: { background: 'rgba(16, 185, 129, 0.15)', color: '#34d399' },
    FASHION: { background: 'rgba(236, 72, 153, 0.15)', color: '#f472b6' }
  };
  const badgeStyle = DOMAIN_BADGE_STYLE[domain] || { background: 'rgba(255,255,255,0.1)', color: '#fff' };
  const icon = DOMAIN_ICONS[domain] || '📦';
  const price = Number(product.price || 0);

  return (
    <Link 
      to={`/products/${product.id}`} 
      style={{
        textDecoration: 'none',
        backgroundColor: '#1b1b32',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        borderRadius: '12px',
        padding: '12px',
        display: 'flex',
        alignItems: 'center',
        gap: '14px',
        transition: 'all 0.25s cubic-bezier(0.4, 0, 0.2, 1)',
        cursor: 'pointer',
        boxShadow: '0 4px 12px rgba(0,0,0,0.2)',
        position: 'relative',
        overflow: 'hidden',
        width: '100%',
        boxSizing: 'border-box'
      }}
      onMouseOver={e => {
        e.currentTarget.style.borderColor = '#00e58f';
        e.currentTarget.style.transform = 'translateY(-2px)';
        e.currentTarget.style.boxShadow = '0 6px 20px rgba(0, 229, 143, 0.15)';
      }}
      onMouseOut={e => {
        e.currentTarget.style.borderColor = 'rgba(255, 255, 255, 0.08)';
        e.currentTarget.style.transform = 'translateY(0)';
        e.currentTarget.style.boxShadow = '0 4px 12px rgba(0,0,0,0.2)';
      }}
    >
      {/* Product Image */}
      <div style={{
        width: '56px',
        height: '56px',
        borderRadius: '8px',
        backgroundColor: '#121220',
        overflow: 'hidden',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        flexShrink: 0,
        border: '1px solid rgba(255, 255, 255, 0.05)'
      }}>
        {product.image_url && !imgError ? (
          <img 
            src={product.image_url} 
            alt={product.name} 
            onError={() => setImgError(true)} 
            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
          />
        ) : (
          <span style={{ fontSize: '1.5rem' }}>{icon}</span>
        )}
      </div>

      {/* Product Info */}
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: '4px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px' }}>
          <span style={{
            display: 'inline-flex',
            padding: '2px 6px',
            borderRadius: '4px',
            fontSize: '0.62rem',
            fontWeight: '700',
            textTransform: 'uppercase',
            letterSpacing: '0.5px',
            ...badgeStyle
          }}>
            {domain}
          </span>
          {product.score !== undefined && (
            <span style={{ fontSize: '0.65rem', color: 'rgba(255, 255, 255, 0.4)' }}>
              Match: {Math.round(product.score * 100)}%
            </span>
          )}
        </div>
        <h4 style={{ 
          margin: 0, 
          color: 'white', 
          fontSize: '0.88rem', 
          fontWeight: '600',
          whiteSpace: 'nowrap', 
          overflow: 'hidden', 
          textOverflow: 'ellipsis' 
        }}>
          {product.name}
        </h4>
        <span style={{ color: '#00e58f', fontSize: '0.92rem', fontWeight: '700' }}>
          {price.toLocaleString('vi-VN')}₫
        </span>
      </div>
    </Link>
  );
};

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
                boxShadow: '0 4px 15px rgba(0,0,0,0.1)',
                whiteSpace: 'pre-wrap'
              }}>
                {msg.sender === 'bot' ? renderMarkdown(msg.text) : msg.text}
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
                    <ChatbotProductCard key={p.id} product={p} />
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
