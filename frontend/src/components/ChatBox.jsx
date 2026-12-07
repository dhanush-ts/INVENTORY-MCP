import React, { useState } from "react";
import { X, MessageCircle, Send } from "lucide-react";
import { api } from "../api";

const ChatBox = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([
    { text: "Hello! How can I help you today?", isUser: false }
  ]);
  const [input, setInput] = useState("");

  const toggleChatBox = () => {
    setIsOpen(!isOpen);
  };

  const handleSendMessage = async () => {
    if (!input.trim()) return;
  
    // Clear input immediately
    setInput("");
    
    // Add user message
    const userMessage = { text: input, isUser: true };
    setMessages(prev => [...prev, userMessage]);
    
    try {
      const jwt = JSON.parse(localStorage.getItem('jwt'));
      
      const response = await fetch(
        `${api}restaurant/chat/?query=${encodeURIComponent(input)}`,
        {
          headers: {
            'Authorization': `Bearer ${jwt}`
          }
        }
      );
      
      if (!response.ok) throw new Error('Network response was not ok');
      
      const data = await response.json();
      setMessages(prev => [...prev, { text: data.Response, isUser: false }]);
    } catch (error) {
      console.error('Error:', error);
      setMessages(prev => [...prev, { 
        text: "Sorry, I'm having trouble connecting. Please try again later.", 
        isUser: false 
      }]);
    }
  };

  const handleInputKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault(); // Prevent default form submission behavior
      handleSendMessage();
    }
  };

  return (
    <div className="fixed bottom-4 right-4 z-50">
      {isOpen ? (
        <div className="bg-white shadow-xl rounded-lg w-80 h-[32rem] flex flex-col transition-all duration-300 ease-in-out transform translate-y-0 opacity-100">
          <div className="flex justify-between items-center p-4 border-b">
            <h2 className="text-lg font-semibold text-gray-800">Chat</h2>
            <button onClick={toggleChatBox} className="text-gray-500 hover:text-gray-700 transition-colors">
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="flex-grow overflow-y-auto p-4 space-y-4">
            {messages.map((message, index) => (
              <div
                key={index}
                className={`p-2 rounded-lg max-w-[80%] ${
                  message.isUser 
                    ? "bg-orange-100 ml-auto" 
                    : "bg-gray-100 mr-auto"
                }`}
              >
                {message.text}
              </div>
            ))}
          </div>
          <div className="p-4 border-t">
            <div className="relative">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleInputKeyDown} // Changed from onKeyPress to onKeyDown
                placeholder="Type a message..."
                className="w-full p-2 pr-10 border rounded-full focus:outline-none focus:ring-2 focus:ring-orange-300"
              />
              <button 
                onClick={handleSendMessage}
                className="absolute right-2 top-1/2 transform -translate-y-1/2 text-orange-500 hover:text-orange-600"
              >
                <Send className="h-5 w-5" />
              </button>
            </div>
          </div>
        </div>
      ) : (
        <button
          onClick={toggleChatBox}
          className="bg-orange-500 hover:bg-orange-600 text-white p-3 rounded-full shadow-lg transition-colors duration-300 flex items-center justify-center"
        >
          <MessageCircle className="h-6 w-6" />
        </button>
      )}
    </div>
  );
};

export default ChatBox;