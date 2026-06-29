const BASE_URL = "http://localhost:8000/api/cloud";

// Fetch all logbook entries (newest first)
export async function getLogbookEntries(limit = 50) {
  const res = await fetch(`${BASE_URL}/logbook?limit=${limit}`);
  const data = await res.json();
  return data.documents || [];
}

// Fetch all tea leaf image entries (newest first)
export async function getTeaLeafEntries(limit = 50) {
  const res = await fetch(`${BASE_URL}/tea-leaves?limit=${limit}`);
  const data = await res.json();
  return data.documents || [];
}

// Get counts for dashboard
export async function getStats() {
  const res = await fetch(`${BASE_URL}/stats`);
  return res.json();
}
