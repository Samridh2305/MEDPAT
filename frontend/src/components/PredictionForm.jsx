import { useState } from "react";
import api from "../api/medpatapi";

function errorMessage(error) {
  const detail = error.response?.data?.detail;

  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg.replace("Value error, ", "")).join(" ");
  }

  return detail || "Prediction failed. Is the backend running?";
}

function PredictionForm({
  reportId,
  setPrediction
}) {

  const [age, setAge] = useState("");
  const [sex, setSex] = useState("");
  const [systolic, setSystolic] = useState("");
  const [diastolic, setDiastolic] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handlePrediction = async (event) => {
    event.preventDefault();

    try {
      setLoading(true);
      setError("");
      setPrediction(null);

      const response = await api.post(
        `/reports/${reportId}/predict`,
        {
          age: Number(age),
          sex,
          systolic_bp: systolic === "" ? null : Number(systolic),
          diastolic_bp: diastolic === "" ? null : Number(diastolic),
        }
      );

      setPrediction(response.data);

    } catch (error) {

      console.log(error);
      setError(errorMessage(error));

    } finally {
      setLoading(false);

    }
  };

  return (
    <form onSubmit={handlePrediction}>
      <h2>Risk Estimate</h2>

      <div className="patient-fields">
        <label>
          Age
          <input
            type="number"
            min="20"
            max="120"
            required
            value={age}
            onChange={(e) => setAge(e.target.value)}
          />
        </label>

        <label>
          Sex
          <select
            required
            value={sex}
            onChange={(e) => setSex(e.target.value)}
          >
            <option value="">Select</option>
            <option value="female">Female</option>
            <option value="male">Male</option>
          </select>
        </label>

        <label>
          Systolic BP (optional)
          <input
            type="number"
            min="60"
            max="260"
            placeholder="e.g. 120"
            value={systolic}
            onChange={(e) => setSystolic(e.target.value)}
          />
        </label>

        <label>
          Diastolic BP (optional)
          <input
            type="number"
            min="30"
            max="160"
            placeholder="e.g. 80"
            value={diastolic}
            onChange={(e) => setDiastolic(e.target.value)}
          />
        </label>
      </div>

      <button type="submit" disabled={loading}>
        {loading ? "Predicting..." : "Predict Diseases"}
      </button>

      {error && <p className="form-error" role="alert">{error}</p>}
    </form>
  );
}

export default PredictionForm;
