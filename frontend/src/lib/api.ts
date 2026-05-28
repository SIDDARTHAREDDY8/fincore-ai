import axios from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost/api";
const AI_BASE = process.env.NEXT_PUBLIC_AI_URL || "http://localhost/ai";

export const api = axios.create({ baseURL: API_BASE });
export const aiApi = axios.create({ baseURL: AI_BASE });

// Attach JWT token to every request
const attachToken = (instance: typeof api) => {
  instance.interceptors.request.use((config) => {
    const token = localStorage.getItem("access_token");
    if (token) config.headers.Authorization = `Bearer ${token}`;
    return config;
  });

  instance.interceptors.response.use(
    (res) => res,
    (err) => {
      if (err.response?.status === 401) {
        localStorage.removeItem("access_token");
        window.location.href = "/login";
      }
      return Promise.reject(err);
    }
  );
};

attachToken(api);
attachToken(aiApi);

// ─── Auth ─────────────────────────────────────────────────────
export const authApi = {
  register: (data: { email: string; full_name: string; password: string }) =>
    api.post("/auth/register", data),
  login: (email: string, password: string) =>
    api.post("/auth/login", { email, password }),
  me: () => api.get("/auth/me"),
};

// ─── Accounts ─────────────────────────────────────────────────
export const accountsApi = {
  list: () => api.get("/accounts"),
  getLinkToken: () => api.post("/accounts/plaid/link-token"),
  exchangeToken: (public_token: string, institution_name: string) =>
    api.post("/accounts/plaid/exchange", { public_token, institution_name }),
  delete: (id: string) => api.delete(`/accounts/${id}`),
};

// ─── Transactions ──────────────────────────────────────────────
export const transactionsApi = {
  list: (params?: Record<string, unknown>) =>
    api.get("/transactions", { params }),
  monthlyAnalytics: (year: number, month: number) =>
    api.get("/transactions/analytics/monthly", { params: { year, month } }),
};

// ─── Budgets ───────────────────────────────────────────────────
export const budgetsApi = {
  get: () => api.get("/budgets"),
  update: (budgets: Array<{ category: string; monthly_limit: number }>) =>
    api.put("/budgets", { budgets }),
};

// ─── AI ────────────────────────────────────────────────────────
export const aiChatApi = {
  chat: (user_id: string, query: string, history: Array<{ role: string; content: string }>) =>
    aiApi.post("/chat", { user_id, query, history }),
  budgetReport: (
    user_id: string,
    spending_data: Array<{ category: string; total: number; count: number }>,
    budgets: Array<{ category: string; monthly_limit: number }>,
  ) =>
    aiApi.post("/insights/budget-report", { user_id, spending_data, budgets }),
  embeddingStatus: (user_id: string) =>
    aiApi.get("/embeddings/status", { params: { user_id } }),
  backfillEmbeddings: (user_id: string) =>
    aiApi.post(`/embeddings/backfill?user_id=${user_id}`),
};
