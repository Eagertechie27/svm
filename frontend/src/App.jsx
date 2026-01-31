import React, { useState } from 'react';
import Enrollment from './components/Enrollment';
import Verification from './components/Verification';
import Admin from './components/Admin';

const NavButton = ({ text, viewName, currentView, setView }) => {
  const isActive = viewName === currentView;
  const activeClasses = 'bg-cyan-600 text-white';
  const inactiveClasses = 'bg-gray-700 text-gray-300 hover:bg-gray-600';
  return (
    <button
      onClick={() => setView(viewName)}
      className={`font-bold py-2 px-4 rounded-lg focus:outline-none focus:shadow-outline transition duration-300 ${isActive ? activeClasses : inactiveClasses}`}
    >
      {text}
    </button>
  );
};

function App() {
  const [view, setView] = useState('admin'); // Default to 'admin' view

  const renderView = () => {
    switch (view) {
      case 'enroll':
        return <Enrollment />;
      case 'verify':
        return <Verification />;
      case 'admin':
        return <Admin />;
      default:
        return <Admin />;
    }
  };

  return (
    <div className="bg-gray-900 min-h-screen flex flex-col items-center justify-center text-white font-sans p-4">
      <h1 className="text-4xl font-bold mb-4 text-cyan-400">VoiceAuth Chain</h1>
      
      <div className="flex space-x-4 mb-8">
        <NavButton text="Enroll User" viewName="enroll" currentView={view} setView={setView} />
        <NavButton text="Verify Identity" viewName="verify" currentView={view} setView={setView} />
        <NavButton text="Admin Dashboard" viewName="admin" currentView={view} setView={setView} />
      </div>
      
      {renderView()}
    </div>
  );
}

export default App;