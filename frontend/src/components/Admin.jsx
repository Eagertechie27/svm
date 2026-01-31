import React, { useState, useEffect } from 'react';
import axios from 'axios';

const adminApiClient = axios.create({ baseURL: 'http://localhost:8000/api/admin' });
const authApiClient = axios.create({ baseURL: 'http://localhost:8000/api' });

// --- New Modal Component for Editing Rules ---
const EditUserModal = ({ user, onClose, onSave }) => {
  const [rules, setRules] = useState({
    allowed_start_hour: user.allowed_start_hour,
    allowed_end_hour: user.allowed_end_hour,
    allowed_latitude: user.allowed_latitude || '',
    allowed_longitude: user.allowed_longitude || '',
    allowed_radius_km: user.allowed_radius_km,
  });

  const handleChange = (e) => {
    const { name, value } = e.target;
    setRules(prev => ({ ...prev, [name]: value }));
  };

  const handleSave = () => {
    // Convert empty strings for lat/lon to null
    const finalRules = {
      ...rules,
      allowed_latitude: rules.allowed_latitude === '' ? null : parseFloat(rules.allowed_latitude),
      allowed_longitude: rules.allowed_longitude === '' ? null : parseFloat(rules.allowed_longitude),
      allowed_start_hour: parseInt(rules.allowed_start_hour),
      allowed_end_hour: parseInt(rules.allowed_end_hour),
      allowed_radius_km: parseFloat(rules.allowed_radius_km)
    };
    onSave(user.id, finalRules);
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-gray-800 p-8 rounded-lg shadow-2xl w-full max-w-lg text-white">
        <h3 className="text-xl font-bold mb-4">Edit Rules for {user.username}</h3>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-400">Allowed Hours (0-23)</label>
            <div className="flex items-center space-x-2">
              <input type="number" name="allowed_start_hour" value={rules.allowed_start_hour} onChange={handleChange} className="... w-1/2"/>
              <span>to</span>
              <input type="number" name="allowed_end_hour" value={rules.allowed_end_hour} onChange={handleChange} className="... w-1/2"/>
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-400">Allowed Location (Lat, Lon)</label>
            <div className="flex items-center space-x-2">
              <input type="number" step="any" name="allowed_latitude" value={rules.allowed_latitude} onChange={handleChange} placeholder="Latitude" className="... w-1/2"/>
              <input type="number" step="any" name="allowed_longitude" value={rules.allowed_longitude} onChange={handleChange} placeholder="Longitude" className="... w-1/2"/>
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-400">Allowed Radius (km)</label>
            <input type="number" step="any" name="allowed_radius_km" value={rules.allowed_radius_km} onChange={handleChange} className="... w-full"/>
          </div>
        </div>
        <div className="mt-6 flex justify-end space-x-4">
          <button onClick={onClose} className="bg-gray-600 hover:bg-gray-500 text-white font-bold py-2 px-4 rounded-lg">Cancel</button>
          <button onClick={handleSave} className="bg-cyan-600 hover:bg-cyan-700 text-white font-bold py-2 px-4 rounded-lg">Save Changes</button>
        </div>
      </div>
    </div>
  );
};


function Admin() {
  const [users, setUsers] = useState([]);
  const [newUsername, setNewUsername] = useState('');
  const [message, setMessage] = useState('');
  const [isError, setIsError] = useState(false);
  const [editingUser, setEditingUser] = useState(null); // State to manage the modal

  const fetchUsers = () => {
    adminApiClient.get('/users')
      .then(response => setUsers(response.data))
      .catch(error => {
        setMessage("Could not fetch user list.");
        setIsError(true);
      });
  };

  useEffect(() => { fetchUsers(); }, []);

  const handleRegister = async (e) => {
    // ... (this function is unchanged)
  };

  // --- NEW: Delete Handler ---
  const handleDelete = (userId, username) => {
    if (window.confirm(`Are you sure you want to delete the user '${username}'?`)) {
      adminApiClient.delete(`/users/${userId}`)
        .then(() => {
          setMessage(`User '${username}' deleted successfully.`);
          setIsError(false);
          fetchUsers(); // Refresh the list
        })
        .catch(error => {
          setMessage(error.response?.data?.detail || 'Failed to delete user.');
          setIsError(true);
        });
    }
  };

  // --- NEW: Update Handler ---
  const handleUpdateRules = (userId, rules) => {
    adminApiClient.put(`/users/${userId}`, rules)
      .then(response => {
        setMessage(`Rules for user '${response.data.username}' updated successfully.`);
        setIsError(false);
        setEditingUser(null); // Close the modal
        fetchUsers(); // Refresh the list
      })
      .catch(error => {
        setMessage(error.response?.data?.detail || 'Failed to update rules.');
        setIsError(true);
      });
  };

  return (
    <div className="bg-gray-800 p-8 rounded-lg shadow-2xl w-full max-w-4xl">
      {/* --- RENDER THE MODAL WHEN A USER IS BEING EDITED --- */}
      {editingUser && <EditUserModal user={editingUser} onClose={() => setEditingUser(null)} onSave={handleUpdateRules} />}

      <h2 className="text-2xl font-bold mb-6 text-center text-gray-300">Admin Dashboard</h2>
      
      {/* Register New User Form (unchanged) */}
      
      {/* User List Table (with updated buttons) */}
      <div>
        <h3 className="text-lg font-semibold mb-3">Managed Users</h3>
        <div className="overflow-x-auto">
          <table className="min-w-full bg-gray-900 rounded-lg">
            {/* ... (thead is unchanged) ... */}
            <tbody className="divide-y divide-gray-700">
              {users.map(user => (
                <tr key={user.id}>
                  <td className="px-6 py-4 ...">{user.username}</td>
                  <td className="px-6 py-4 ...">{user.status}</td>
                  <td className="px-6 py-4 ...">
                    {/* --- UPDATED BUTTONS --- */}
                    <button onClick={() => setEditingUser(user)} className="text-cyan-400 hover:text-cyan-300 mr-4">Edit Rules ✏️</button>
                    <button onClick={() => handleDelete(user.id, user.username)} className="text-red-500 hover:text-red-400">Delete 🗑️</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export default Admin;