export function health(checks) {
  const values = Object.values(checks);
  return values.length ? Math.round(100 * values.filter(Boolean).length / values.length) : null;
}

export function errorMessage(error) {
  const detail = error.response?.data?.detail;
  return typeof detail === 'string' ? detail : 'Request failed. Check your GitHub connection and try again.';
}
