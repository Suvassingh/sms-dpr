import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:5000/api",
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("eduflow_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  const url = config.url || "";
  const activeBranch = localStorage.getItem("sms_active_branch");
  if (activeBranch && activeBranch !== "all" && !url.includes("/auth/") && !url.includes("/platform/")) {
    config.headers["X-Branch-Id"] = activeBranch;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const url = err.config?.url || "";
    const isAuthRequest = url.includes("/auth/");
    // Only force-logout/redirect when an already-authenticated session expires,
    // NOT on login attempts — otherwise a failed login reloads the whole page.
    if (err.response?.status === 401 && !isAuthRequest) {
      localStorage.removeItem("eduflow_token");
      localStorage.removeItem("eduflow_user");
      localStorage.removeItem("sms_active_branch");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  }
);

export default api;
