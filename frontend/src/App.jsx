import React from "react";
import { AllRoutes } from "./routes/AllRoutes";
import ChatBox from "./components/ChatBox";

function App() {
  return (
    <div>
      <AllRoutes />
      <ChatBox />
    </div>
  );
}

export default App;