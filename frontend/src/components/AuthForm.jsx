import { useState } from "react";
import api from "../api/medpatapi";

function errorMessage(error) {
  if (!error.response) return "Could not connect. Is the backend running?";

  const detail = error.response.data?.detail;
  if (typeof detail === "string") return detail;
  if (error.response.status === 422) return "Enter a valid email and password.";
  return "Something went wrong. Please try again.";
}

function AuthForm({ notice, onSignedIn }) {
  const [creating, setCreating] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();

    try {
      setLoading(true);
      setError("");

      const response = await api.post(
        creating ? "/auth/register" : "/auth/login",
        { email, password }
      );

      onSignedIn(response.data);
    } catch (error) {
      setError(errorMessage(error));
      setLoading(false);
    }
  };

  return (
    <form className="card auth-form" onSubmit={handleSubmit}>
      <h2>{creating ? "Create Account" : "Sign In"}</h2>

      {notice && <p className="prediction-note">{notice}</p>}

      <label>
        Email
        <input
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </label>

      <label>
        {creating ? "Password (at least 8 characters)" : "Password"}
        <input
          type="password"
          autoComplete={creating ? "new-password" : "current-password"}
          minLength={creating ? 8 : undefined}
          maxLength={128}
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </label>

      <button type="submit" disabled={loading}>
        {loading ? "Please wait..." : creating ? "Create account" : "Sign in"}
      </button>

      {error && <p className="form-error" role="alert">{error}</p>}

      <button
        type="button"
        className="link-button"
        onClick={() => {
          setCreating(!creating);
          setError("");
        }}
      >
        {creating
          ? "Already have an account? Sign in"
          : "New here? Create an account"}
      </button>
    </form>
  );
}

export default AuthForm;
