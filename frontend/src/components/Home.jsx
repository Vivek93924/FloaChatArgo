// FloatChatApp.js
import React, { useState, useEffect, useRef } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts';
import axios from 'axios';
import {
  Search,
  Mic,
  Download,
  Moon,
  Sun,
  Waves,
  MapPin,
  BarChart3,
  Settings,
  Send,
  Compass,
  Thermometer,
  Droplets,
  LogIn,
  UserPlus,
  X,
  User,
  LogOut,
  Menu,
} from 'lucide-react';
import './Home.css';

const API_URL = "http://127.0.0.1:8000"; // FastAPI backend URL

// Helper function to create a new session object
const createNewSession = (title = "New Chat") => ({
  id: Date.now(),
  title: title,
  messages: []
});

const FloatChatApp = () => {
  const [query, setQuery] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isDark, setIsDark] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [latestData, setLatestData] = useState([]);

  // **CRITICAL STATES FOR SESSION MANAGEMENT**
  // Initialize with one default session
  const [sessions, setSessions] = useState(() => [createNewSession()]); 
  const [activeSessionId, setActiveSessionId] = useState(sessions[0].id);

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [showLogin, setShowLogin] = useState(false);
  const [showSignup, setShowSignup] = useState(false);
  const [user, setUser] = useState(null);
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  // Auth helpers
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [authError, setAuthError] = useState("");

  const chatRef = useRef(null);
  const mapRef = useRef(null);
  const recognitionRef = useRef(null);
  const profileMenuRef = useRef(null);
  const sidebarRef = useRef(null); // Ref for sidebar for click outside logic

  // Mock ARGO data for demo (kept for completeness)
  const mockData = [
    { id: 1, latitude: 25.5, longitude: -45.2, temperature: 18.5, salinity: 36.2, depth: 150, time: '2024-03-15T10:00:00Z' },
    { id: 2, latitude: 26.1, longitude: -44.8, temperature: 19.2, salinity: 36.0, depth: 200, time: '2024-03-15T11:00:00Z' },
    { id: 3, latitude: 24.9, longitude: -45.6, temperature: 17.8, salinity: 36.4, depth: 180, time: '2024-03-15T12:00:00Z' },
  ];

  const quickSuggestions = [
    { icon: Thermometer, text: "Temperature profiles near equator", className: "temperature" },
    { icon: Droplets, text: "Salinity data Arabian Sea March 2024", className: "salinity" },
    { icon: MapPin, text: "Find nearest active floats", className: "location" },
    { icon: BarChart3, text: "BGC parameters last 30 days", className: "bgc" },
  ];

  // --- Session Management Handlers ---

  const handleNewChat = () => {
    const newSession = createNewSession();
    // Add the new session to the beginning of the list
    setSessions(prev => [newSession, ...prev.filter(s => s.messages.length > 0)]);
    setActiveSessionId(newSession.id);
    setChatHistory([]); // Cleared by useEffect, but good practice
    setLatestData([]);
    setSidebarOpen(false); // Close sidebar after new chat
    const input = document.querySelector(".query-input");
    if (input) input.focus();
  };

  const handleSelectSession = (id) => {
    setActiveSessionId(id);
  };

  // Effect to load messages from the active session into chatHistory
  useEffect(() => {
    const activeSession = sessions.find(s => s.id === activeSessionId);
    if (activeSession) {
      setChatHistory(activeSession.messages);
      // Update latestData from the last bot message in the session if available
      const lastBotMessage = activeSession.messages.slice().reverse().find(msg => msg.role === 'bot' && msg.data?.length > 0);
      setLatestData(lastBotMessage ? lastBotMessage.data : []);
    } else if (sessions.length > 0) {
      // Fallback if the active ID is missing (e.g., after loading history)
      setActiveSessionId(sessions[0].id);
    }
  }, [activeSessionId, sessions]);


  // --- General Effects ---

  // Handle click outside for profile menu
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (profileMenuRef.current && !profileMenuRef.current.contains(event.target)) {
        setShowProfileMenu(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Handle click outside for sidebar
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (sidebarRef.current && !sidebarRef.current.contains(event.target)) {
        setSidebarOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  // Auto-scroll chat history
  useEffect(() => {
    if (chatRef.current) {
      chatRef.current.scrollTop = chatRef.current.scrollHeight;
    }
  }, [chatHistory]);

  // Load user from local storage
  useEffect(() => {
    const savedUser = localStorage.getItem('floatChatUser');
    if (savedUser) {
      try {
        const userData = JSON.parse(savedUser);
        if (userData && userData.id && userData.email) {
          setUser(userData);
        } else {
          localStorage.removeItem('floatChatUser');
        }
      } catch (error) {
        console.error("Error parsing saved user:", error);
        localStorage.removeItem('floatChatUser');
      }
    }
  }, []);

  // Load user chat history when user logs in/out
  useEffect(() => {
    if (user) {
      loadChatHistory();
    } else {
        // Reset to default session if user logs out
        // Only keep the first (empty) session
        setSessions([createNewSession()]);
        setActiveSessionId(sessions[0].id);
        setChatHistory([]);
    }
  }, [user]);

  // --- API & Auth Logic ---

  const loadChatHistory = async () => {
    if (!user) return;
    
    try {
      const res = await axios.get(`${API_URL}/sematic/history/${user.id}`);
      if (res.data.chat_history && res.data.chat_history.length > 0) {
        // Convert stored chat history to frontend message format
        const formattedMessages = res.data.chat_history.flatMap(chat => [
          { role: "user", content: chat.query, timestamp: new Date(chat.timestamp) },
          { ...chat.response, timestamp: new Date(chat.timestamp), data: chat.response.data || [] }
        ]).sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));

        const historySession = {
            id: Date.now() + 1, // Ensure a unique ID
            title: formattedMessages[0].content.substring(0, 30) + '...',
            messages: formattedMessages
        };

        // Create a new default session and prepend the loaded history
        const defaultSession = createNewSession();
        setSessions([defaultSession, historySession]);
        setActiveSessionId(historySession.id); // Set active to loaded history
        
      } else {
        // If no history, ensure we start a clean new session
        handleNewChat();
      }
    } catch (err) {
      console.error("Error loading chat history:", err);
      // Start a fresh chat on error
      handleNewChat(); 
    }
  };

  const handleSignupSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    const formData = new FormData(e.target);
    const username = formData.get('username');
    const email = formData.get('email');
    const password = formData.get('password');
    const confirmPassword = formData.get('confirmPassword');

    if (password !== confirmPassword) {
      setAuthError("Passwords do not match");
      return;
    }
    if (password.length < 6) {
      setAuthError("Password must be at least 6 characters long");
      return;
    }

    try {
      const res = await axios.post(`${API_URL}/signup`, { username, email, password });
      
      const userData = {
        id: res.data.user.id,
        username: res.data.user.username,
        email: res.data.user.email,
        avatar: res.data.user.avatar || `https://ui-avatars.com/api/?name=${encodeURIComponent(username)}&background=random`,
        name: res.data.user.name || username
      };
      
      setUser(userData);
      localStorage.setItem('floatChatUser', JSON.stringify(userData));
      setShowSignup(false);
      setAuthError("");
    } catch (err) {
      const errorMessage = err.response?.data?.detail || "Signup failed. Please try again.";
      setAuthError(errorMessage);
      console.error("Signup error:", err);
    }
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    const formData = new FormData(e.target);
    const email = formData.get('email');
    const password = formData.get('password');

    try {
      const res = await axios.post(`${API_URL}/login`, { email, password });
      
      const userData = {
        id: res.data.user.id,
        username: res.data.user.username,
        email: res.data.user.email,
        avatar: res.data.user.avatar || `https://ui-avatars.com/api/?name=${encodeURIComponent(res.data.user.username)}&background=random`,
        name: res.data.user.name || res.data.user.username
      };
      
      setUser(userData);
      localStorage.setItem('floatChatUser', JSON.stringify(userData));
      setShowLogin(false);
      setAuthError("");
    } catch (err) {
      const errorMessage = err.response?.data?.detail || "Login failed. Please check your credentials.";
      setAuthError(errorMessage);
      console.error("Login error:", err);
    }
  };

  const handleLogout = () => {
    setUser(null);
    setChatHistory([]);
    localStorage.removeItem('floatChatUser');
    setShowProfileMenu(false);
  };

  // ---------------- Chat - MODIFIED ----------------
  const handleQuery = async (inputQuery) => {
    const userQuery = inputQuery || query;
    if (!userQuery.trim() || isLoading) return;

    setIsLoading(true);
    const userMessage = { role: "user", content: userQuery, timestamp: new Date() };

    // 1. Update session and chatHistory with user message
    setSessions(prevSessions => {
        const updatedSessions = prevSessions.map(session => {
            if (session.id === activeSessionId) {
                // For the first message, update the session title
                const newTitle = session.messages.length === 0 ? userQuery.substring(0, 30) + (userQuery.length > 30 ? '...' : '') : session.title;
                return { 
                    ...session, 
                    messages: [...session.messages, userMessage],
                    title: newTitle 
                };
            }
            return session;
        });
        return updatedSessions;
    });
    setChatHistory(prev => [...prev, userMessage]);


    try {
      const requestData = user 
        ? { query: userQuery, user_id: user.id }
        : { query: userQuery };
      
      const res = await axios.post(`${API_URL}/sematic`, requestData);

      const botMessage = {
        role: "bot",
        content: res.data.content,
        data: res.data.data || [],
        summary: res.data.summary || null,
        timestamp: new Date(res.data.timestamp || new Date())
      };
      
      // 2. Update the active session with the bot response
      setSessions(prevSessions => {
        return prevSessions.map(session => {
            if (session.id === activeSessionId) {
                return { 
                    ...session, 
                    messages: [...session.messages, botMessage] 
                };
            }
            return session;
        });
      });

      // 3. Update chatHistory for immediate UI display
      setChatHistory(prev => [...prev, botMessage]);

      if (botMessage.data.length > 0) {
        setLatestData(botMessage.data);
      }

    } catch (err) {
      console.error("Chat error:", err);
      const errorMessage = {
        role: "bot",
        content: "Sorry, I encountered an error processing your request. Please try again.",
        timestamp: new Date()
      };
      
      // 4. Update session and chat history with error message
      setSessions(prevSessions => {
        return prevSessions.map(session => {
            if (session.id === activeSessionId) {
                return { ...session, messages: [...session.messages, errorMessage] };
            }
            return session;
        });
      });
      setChatHistory(prev => [...prev, errorMessage]);

    } finally {
      setIsLoading(false);
      setQuery("");
    }
  };

  // ---------------- Voice Recognition ----------------
  const startVoiceInput = () => {
    if (!user) { setShowLogin(true); return; } // Require login for voice

    if (isRecording && recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch(e){ console.warn(e); }
      return;
    }

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) { alert("Browser does not support Speech Recognition."); return; }

    const recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    recognitionRef.current = recognition;
    setIsRecording(true);

    recognition.onresult = (event) => {
      let transcript = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        transcript += event.results[i][0].transcript;
      }
      setQuery(transcript);

      const lastResultIndex = event.results.length - 1;
      if (event.results[lastResultIndex] && event.results[lastResultIndex].isFinal) {
        handleQuery(transcript);
      }
    };

    recognition.onerror = () => { setIsRecording(false); recognitionRef.current = null; };
    recognition.onend = () => { setIsRecording(false); recognitionRef.current = null; };

    try { recognition.start(); } catch(e){ console.warn(e); setIsRecording(false); recognitionRef.current=null; }
  };

  // ---------------- CSV Export ----------------
  const exportData = (data) => {
    if (!Array.isArray(data) || data.length === 0) return;
    const csv = data.map(row => Object.values(row).join(',')).join('\n');
    const headers = Object.keys(data[0]).join(',');
    const csvContent = headers + '\n' + csv;
    
    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'argo_ocean_data.csv';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  // ---------------- UI Components ----------------
  

  const ProfileMenu = () => (
    user && (
      <div className="profile-menu" ref={profileMenuRef}>
        <div className="profile-header">
          <img src={user.avatar} alt={user.name} className="profile-avatar"/>
          <div className="profile-info">
            <h4>{user.name}</h4>
            <p>{user.email}</p>
          </div>
        </div>
        <div className="profile-menu-items">
          <button className="profile-menu-item"><Settings size={16}/> Settings</button>
          <button 
             className="profile-menu-item"
             onClick={() => {exportData(latestData); setShowProfileMenu(false);}}
          >
             <Download size={16}/> Export Last Data
          </button>
          <button className="profile-menu-item" onClick={handleLogout}><LogOut size={16}/> Logout</button>
        </div>
      </div>
    )
  );

  const Modal = ({ title, onClose, children }) => (
    <div className="modal-overlay">
      <div className="modal">
        <div className="modal-header">
          <h3>{title}</h3>
          <button className="close-btn" onClick={onClose}><X size={18}/></button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );

  return (
    <div className={`floatchat-container chat-layout ${isDark?'dark':''}`}>
      
      {/* Animated Background */}
      <div className="animated-background">
        <div className="bg-bubble-1"></div>
        <div className="bg-bubble-2"></div>
        <div className="bg-bubble-3"></div>
      </div>

      {/* Sidebar - Fixed Position */}
      <div ref={sidebarRef} className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <button className="new-chat-btn" onClick={handleNewChat}>+ New Chat</button>
        <div className="chat-session-list">
          {sessions.map(s => (
            <div 
              key={s.id} 
              className={`chat-session-item ${s.id === activeSessionId ? 'active' : ''}`}
              onClick={() => handleSelectSession(s.id)}
            >
              {s.title}
            </div>
          ))}
        </div>
      </div>

      {/* 2. Main Chat Area - Flex column layout for fixed top/bottom and scrollable middle */}
      <div className="chat-main-area">
        
        {/* Header - Fixed at Top (via flex container logic) */}
        <header className="header chat-header-fixed">
          <div className="header-title-container">
             
            <Waves className="header-icon" />
            <h1 className="header-title">FloatChat</h1>
          </div>
          <p className="header-subtitle">
            Explore the ocean's mysteries with AI-powered ARGO float data analysis
          </p>

          {/* Authentication Section */}
          <div className="auth-top-right">
            {user ? (
              <div className="profile-section">
                <button 
                  className="profile-button"
                  onClick={() => setShowProfileMenu(!showProfileMenu)}
                >
                  <img 
                    src={user.avatar} 
                    alt={user.name} 
                    className="profile-avatar-small" 
                    onError={(e) => {
                      e.target.src = `https://ui-avatars.com/api/?name=${encodeURIComponent(user.name)}&background=random`;
                    }}
                  />
                  <span className="profile-name">{user.name}</span>
                </button>
                {showProfileMenu && <ProfileMenu />}
              </div>
            ) : (
              <>
                <button className="nav-btn login-btn" onClick={() => setShowLogin(true)}>
                  <LogIn size={16} /> Login
                </button>
                <button className="nav-btn signup-btn" onClick={() => setShowSignup(true)}>
                  <UserPlus size={16} /> Signup
                </button>
              </>
            )}
            <button 
              className="nav-btn visualize-btn" 
              onClick={() => window.open("http://localhost:8501", "_blank")}
            >
              <BarChart3 size={16} /> Visualize
            </button>
          </div>
          
          {/* Controls below main title */}
          <div className="controls">
            <div className="controls-left">
              <button
                onClick={() => setIsDark(!isDark)}
                className="control-button theme-toggle"
              >
                {isDark ? <Sun size={20} /> : <Moon size={20} />}
              </button>
              <button
                onClick={() => setSidebarOpen(!sidebarOpen)}
                className="control-button settings sidebar-toggle-btn"
              >
                <Settings size={20} />
              </button>
            </div>
            <div className="controls-right">
              <div className="compass-indicator">
                <Compass className="compass-icon" />
                <span className="compass-text">
                  {user ? `Welcome, ${user.name}!` : 'Try voice commands - no login required!'}
                </span>
              </div>
            </div>
          </div>
        </header>

        {/* 3. Chat History - Scrollable Area (flex-grow: 1) */}
        <div ref={chatRef} className="chat-history-scroll">
          <div className="chat-messages-container">
             {/* Quick Suggestions before history if history is empty */}
             {chatHistory.length === 0 && (
                <div className="suggestions-grid chat-start-padding">
                    {quickSuggestions.map((suggestion, i) => (
                        <button
                            key={i}
                            onClick={() => handleQuery(suggestion.text)}
                            className={`suggestion-card ${suggestion.className}`}
                        >
                            <div className="suggestion-content">
                                <suggestion.icon className="suggestion-icon" />
                                <span className="suggestion-text">{suggestion.text}</span>
                            </div>
                        </button>
                    ))}
                </div>
            )}
            {/* The main chat content starts here */}
            {chatHistory.length === 0 ? (
              <div className="chat-empty">
                <Waves className="chat-empty-icon" />
                <p className="chat-empty-text">
                  {user 
                    ? "Start exploring ocean data by asking a question." 
                    : "Start exploring ocean data using text or voice commands. Login to save your history."
                  }
                </p>
                {!user && (
                  <button 
                    className="auth-prompt-button"
                    onClick={() => setShowLogin(true)}
                  >
                    <LogIn size={16} />
                    Login to Save History
                  </button>
                )}
              </div>
            ) : (
              <div className="chat-messages">
                {chatHistory.map((msg, i) => (
                  <div key={i} className={`message ${msg.role}`}>
                    <div className={`message-content ${msg.role}`}>
                      <div className="message-header">
                        {msg.role === 'bot' && (<Waves className="message-icon" />)}
                        
                        {msg.role === 'user' && !user && (<User className="message-icon" />)}
                        <div className="message-body">
                          <p className="message-text">{msg.content}</p>
                          {/* Render Data Table if the bot response contains data */}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
                {isLoading && (
                  <div className="loading-message">
                    <div className="loading-content">
                      <Waves className="loading-icon" />
                      <div className="loading-dots">
                        <div className="loading-dot"></div>
                        <div className="loading-dot"></div>
                        <div className="loading-dot"></div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* 4. Query Input - Fixed at Bottom */}
        <div className="query-section query-input-fixed">
          <div className="query-form">
            <div className="query-input-container">
              <Search className="query-search-icon" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Ask about ocean temperatures, salinity, float locations... Try voice commands!"
                className="query-input"
                onKeyPress={(e) => e.key === 'Enter' && handleQuery()}
              />
            </div>
            <button
              onClick={() => handleQuery()}
              disabled={isLoading}
              className="send-button"
            >
              {isLoading ? (
                <div className="loading-spinner" />
              ) : (
                <Send size={20} />
              )}
              Send
            </button>
            <button
              onClick={startVoiceInput}
              className={`voice-button ${isRecording ? 'recording' : ''}`}
              title={isRecording ? "Click to stop" : "Click to speak"}
            >
              <Mic size={20} />
            </button>
          </div>
        </div>
      </div>

      {/* Login Modal */}
      {showLogin && (
        <Modal title="Login to FloatChat" onClose={() => {setShowLogin(false); setAuthError("");}}>
          <form className="auth-form" onSubmit={handleLoginSubmit}>
            {authError && <div className="auth-error">{authError}</div>}
            
            <div className="form-group">
              <label>Email</label>
              <input type="email" name="email" placeholder="Enter your email" required />
            </div>

            <div className="form-group">
              <label>Password</label>
              <div className="password-field">
                <input
                  type={showPassword ? "text" : "password"}
                  name="password"
                  placeholder="Enter your password"
                  required
                />
                <button
                  type="button"
                  className="toggle-pass"
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? "🙈" : "👁️"}
                </button>
              </div>
            </div>

            <div className="form-options">
              <label>
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={() => setRememberMe(!rememberMe)}
                />
                Remember me
              </label>
            </div>

            <div className="auth-form-actions">
              <button type="submit" className="auth-submit-btn">Login</button>
              <button type="button" className="auth-cancel-btn" onClick={() => {setShowLogin(false); setAuthError("");}}>Cancel</button>
            </div>

            <div className="auth-switch">
              <p>Don't have an account? <button type="button" onClick={() => {setShowLogin(false); setShowSignup(true); setAuthError("");}}>Sign up</button></p>
            </div>
          </form>
        </Modal>
      )}

      {/* Signup Modal */}
      {showSignup && (
        <Modal title="Signup for FloatChat" onClose={() => {setShowSignup(false); setAuthError("");}}>
          <form className="auth-form" onSubmit={handleSignupSubmit}>
            {authError && <div className="auth-error">{authError}</div>}
            
            <div className="form-group">
              <label>Username</label>
              <input type="text" name="username" placeholder="Enter a username" required />
            </div>

            <div className="form-group">
              <label>Email</label>
              <input type="email" name="email" placeholder="Enter your email" required />
            </div>

            <div className="form-group">
              <label>Password</label>
              <div className="password-field">
                <input
                  type={showPassword ? "text" : "password"}
                  name="password"
                  placeholder="Create a password"
                  required
                />
                <button
                  type="button"
                  className="toggle-pass"
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? "🙈" : "👁️"}
                </button>
              </div>
            </div>

            <div className="form-group">
              <label>Confirm Password</label>
              <input
                type="password"
                name="confirmPassword"
                placeholder="Re-enter password"
                required
              />
            </div>

            <div className="auth-form-actions">
              <button type="submit" className="auth-submit-btn">Signup</button>
              <button type="button" className="auth-cancel-btn" onClick={() => {setShowSignup(false); setAuthError("");}}>Cancel</button>
            </div>

            <div className="auth-switch">
              <p>Already have an account? <button type="button" onClick={() => {setShowSignup(false); setShowLogin(true); setAuthError("");}}>Login</button></p>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}

export default FloatChatApp;