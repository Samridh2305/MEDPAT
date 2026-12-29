import axios from "axios";

export const SIGNED_OUT_EVENT = "medpat:signed-out";

const api = axios.create({
  baseURL: "http://localhost:8000",
  // Send the sign-in cookie
  withCredentials: true,
});

// A 401 outside the sign-in form means the session has ended
api.interceptors.response.use(undefined, (error) => {
  if (
    error.response?.status === 401 &&
    !error.config.url.startsWith("/auth/")
  ) {
    window.dispatchEvent(new Event(SIGNED_OUT_EVENT));
  }
  return Promise.reject(error);
});

export default api;
