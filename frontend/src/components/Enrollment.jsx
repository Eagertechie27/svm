import React, { useState, useRef } from 'react';
import axios from 'axios';

const apiClient = axios.create({ baseURL: 'http://localhost:8000/api' });

function Enrollment() {
  const [username, setUsername] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [recordedSamples, setRecordedSamples] = useState([]);
  const [message, setMessage] = useState('Please record sample 1 of 3.');
  const [isError, setIsError] = useState(false);
  
  const mediaRecorder = useRef(null);
  const audioChunks = useRef([]);
  const PASSPHRASE = "My voice is my password";
  const SAMPLES_REQUIRED = 3;

  const setupMediaRecorder = (stream) => {
    mediaRecorder.current = new MediaRecorder(stream, { mimeType: 'audio/webm' });
    mediaRecorder.current.ondataavailable = (event) => audioChunks.current.push(event.data);
    mediaRecorder.current.onstop = () => {
        const blob = new Blob(audioChunks.current, { type: 'audio/webm' });
        const newSamples = [...recordedSamples, blob];
        setRecordedSamples(newSamples);
        audioChunks.current = [];
        if (newSamples.length < SAMPLES_REQUIRED) {
            setMessage(`Sample ${newSamples.length} complete. Ready for sample ${newSamples.length + 1}.`);
        } else {
            setMessage(`All ${SAMPLES_REQUIRED} samples recorded. Ready to submit.`);
        }
    };
  };

  const startRecording = async () => {
    if (recordedSamples.length >= SAMPLES_REQUIRED) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      setupMediaRecorder(stream);
      mediaRecorder.current.start();
      setIsRecording(true);
      setMessage(`Recording sample ${recordedSamples.length + 1}...`);
    } catch (err) {
      setMessage("Could not access microphone. Please check permissions.");
      setIsError(true);
    }
  };

  const stopRecording = () => {
    if (mediaRecorder.current) {
      mediaRecorder.current.stop();
      setIsRecording(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (recordedSamples.length < SAMPLES_REQUIRED || !username) {
        setMessage("Please enter a username and record all 3 voice samples.");
        setIsError(true);
        return;
    }
    const formData = new FormData();
    formData.append('username', username);
    formData.append('audio_file_1', recordedSamples[0], `${username}_sample_1.webm`);
    formData.append('audio_file_2', recordedSamples[1], `${username}_sample_2.webm`);
    formData.append('audio_file_3', recordedSamples[2], `${username}_sample_3.webm`);
    
    setMessage("Submitting...");
    setIsError(false);
    try {
      const response = await apiClient.post('/enroll', formData);
      setMessage(response.data.message);
      setIsError(false);
      setRecordedSamples([]); // Reset for next enrollment
    } catch (error) {
        setMessage(error.response?.data?.detail || 'An unexpected error occurred.');
        setIsError(true);
    }
  };

  return (
    <div className="bg-gray-800 p-8 rounded-lg shadow-2xl w-full max-w-md">
      <h2 className="text-2xl font-bold mb-6 text-center text-gray-300">New User Enrollment</h2>
      <form onSubmit={handleSubmit}>
        <div className="mb-4">
          <label htmlFor="username" className="block text-gray-300 text-sm font-bold mb-2">Username</label>
          <input id="username" type="text" value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Enter your registered username" className="..."/>
        </div>
        <div className="text-center p-4 mb-4 border-2 border-dashed border-gray-600 rounded-lg">
          <p className="font-mono text-xl text-cyan-300">"{PASSPHRASE}"</p>
        </div>
        <div className="text-center mb-4">
            <p className="text-gray-400">Samples Recorded: {recordedSamples.length} / {SAMPLES_REQUIRED}</p>
            <div className="w-full bg-gray-700 rounded-full h-2.5 mt-2">
                <div className="bg-cyan-600 h-2.5 rounded-full" style={{ width: `${(recordedSamples.length / SAMPLES_REQUIRED) * 100}%` }}></div>
            </div>
        </div>
        <div className="flex items-center justify-center space-x-4 mb-4">
          <button type="button" onClick={startRecording} disabled={isRecording || recordedSamples.length >= SAMPLES_REQUIRED} className="...">Record Sample</button>
          <button type="button" onClick={stopRecording} disabled={!isRecording} className="...">Stop</button>
        </div>
        <button type="submit" disabled={recordedSamples.length < SAMPLES_REQUIRED || !username} className="...">Submit Voiceprint</button>
      </form>
      {message && (
        <div className={`mt-4 p-3 rounded-md ...`}>{message}</div>
      )}
    </div>
  );
}

export default Enrollment;