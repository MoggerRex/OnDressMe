const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export async function getJob(jobId) {
  const response = await fetch(`${API_BASE_URL}/api/jobs/${encodeURIComponent(jobId)}`);
  if (!response.ok) {
    throw new Error(`Unable to retrieve job ${jobId}: ${response.status}`);
  }
  return response.json();
}

export async function analyzeColorimetry(image, profileId) {
  const formData = new FormData();
  formData.append('image', image);

  const response = await fetch(
    `${API_BASE_URL}/api/colorimetry?profile_id=${encodeURIComponent(profileId)}`,
    { method: 'POST', body: formData },
  );
  let data;

  try {
    data = await response.json();
  } catch {
    throw new Error('The color analysis service returned an invalid response.');
  }

  if (!response.ok) {
    const message = typeof data.detail === 'string' ? data.detail : 'Unable to analyze this photo.';
    throw new Error(message);
  }
  if (!data.result || typeof data.result.season !== 'string') {
    throw new Error('The color analysis service returned an incomplete result.');
  }

  return data.result;
}

export { API_BASE_URL };
