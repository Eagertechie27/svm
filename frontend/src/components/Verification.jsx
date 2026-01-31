import React, { useState, useRef } from 'react';
import axios from 'axios';

const apiClient = axios.create({ baseURL: 'http://localhost:8000/api' });

function Verification() {
  const [username, setUsername] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState(null);
  const [message, setMessage] = useState('Please say the passphrase to verify your identity.');
  const [isError, setIsError] = useState(false);
  
  const mediaRecorder = useRef(null);
  const audioChunks = useRef([]);
  const PASSPHRASE = "My voice is my password";

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaRecorder.current = new MediaRecorder(stream, { mimeType: 'audio/webm' });
      mediaRecorder.current.ondataavailable = (event) => audioChunks.current.push(event.data);
      mediaRecorder.current.onstop = () => {
        const blob = new Blob(audioChunks.current, { type: 'audio/webm' });
        setAudioBlob(blob);
        audioChunks.current = [];
      };
      mediaRecorder.current.start();
      setIsRecording(true);
      setMessage(`Recording...`);
    } catch (err) {
      setMessage("Could not access microphone.");
      setIsError(true);
    }
  };

  const stopRecording = () => {
    if (mediaRecorder.current) {
      mediaRecorder.current.stop();
      setIsRecording(false);
      setMessage("Recording finished. Ready to verify.");
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!audioBlob || !username) {
        setMessage("Please enter a username and record your voice.");
        setIsError(true);
        return;
    }
    const formData = new FormData();
    formData.append('username', username);
    formData.append('audio_file', audioBlob, `${username}_verification.webm`);
    
    setMessage("Verifying...");
    setIsError(false);
    try {
      const response = await apiClient.post('/verify', formData);
      setMessage(response.data.message);
      setIsError(false);
      setAudioBlob(null);
    } catch (error) {
        setMessage(error.response?.data?.detail || 'An unexpected error occurred.');
        setIsError(true);
    }
  };

  return (
    <div className="bg-gray-800 p-8 rounded-lg shadow-2xl w-full max-w-md">
      <h2 className="text-2xl font-bold mb-6 text-center text-gray-300">Identity Verification</h2>
      <form onSubmit={handleSubmit}>
        <div className="mb-4">
          <label htmlFor="username" className="block text-gray-300 text-sm font-bold mb-2">Username</label>
          <input id="username" type="text" value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Enter your username to verify" className="..."/>
        </div>
        <div className="text-center p-4 mb-4 border-2 border-dashed border-gray-600 rounded-lg">
          <p className="font-mono text-xl text-cyan-300">"{PASSPHRASE}"</p>
        </div>
        <div className="flex items-center justify-center space-x-4 mb-4">
          <button type="button" onClick={startRecording} disabled={isRecording} className="...">Record</button>
          <button type="button" onClick={stopRecording} disabled={!isRecording} className="...">Stop</button>
        </div>
        <button type="submit" disabled={!audioBlob || !username} className="...">Verify Identity</button>
      </form>
      {message && (
        <div className={`mt-4 p-3 rounded-md ...`}>{message}</div>
      )}
    </div>
  );
}

export default Verification;