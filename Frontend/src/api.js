import Cookies from 'js-cookie';

export const API = import.meta.env.VITE_API_URL;
export const authHeaders = () => ({ headers: { Authorization: `Bearer ${Cookies.get("token")}` } });
export const accountWarning = response => {
  const names = response.headers["x-unavailable-accounts"];
  return names ? "Some accounts could not load. Check the connection for " + names + "." : "";
};
