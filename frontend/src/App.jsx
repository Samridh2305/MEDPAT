import "./App.css";
import { useEffect, useState } from "react";
import api, { SIGNED_OUT_EVENT } from "./api/medpatapi";
import AuthForm from "./components/AuthForm";
import UploadForm from "./components/UploadForm";
import QuestionForm from "./components/QuestionForm";
import PredictionForm from "./components/PredictionForm";

function formatRisk(risk, neededLabs) {
  if (risk === null) return `Needs ${neededLabs}`;
  // The models are not accurate enough to tell 0.2% from 0.8%
  if (risk < 1) return "Under 1%";
  if (risk > 99) return "Over 99%";
  return `${risk}%`;
}

function formatKidney(kidney) {
  if (!kidney) return "Needs creatinine";
  if (kidney.egfr === null) return "eGFR needs creatinine";
  return `eGFR ${kidney.egfr} (${kidney.egfr_category})`;
}

function App() {
  // undefined while checking, null when signed out
  const [user, setUser] = useState(undefined);
  const [notice, setNotice] = useState("");
  const [reportData, setReportData] = useState(null);
  const [prediction, setPrediction] = useState(null);

  const hasLabs = reportData?.extracted_values.length > 0;

  const handleReportUpload = (data) => {
    setReportData(data);
    setPrediction(null);
  };

  const showSignIn = (message) => {
    setUser(null);
    setNotice(message);
    setReportData(null);
    setPrediction(null);
  };

  useEffect(() => {
    const handleSessionEnd = () =>
      showSignIn("Your session has ended. Please sign in again.");

    window.addEventListener(SIGNED_OUT_EVENT, handleSessionEnd);

    api
      .get("/auth/me")
      .then((response) => setUser(response.data))
      .catch(() => setUser(null));

    return () => window.removeEventListener(SIGNED_OUT_EVENT, handleSessionEnd);
  }, []);

  const handleSignOut = async () => {
    try {
      await api.post("/auth/logout");
      showSignIn("");
    } catch {
      alert("Could not sign out. Is the backend running?");
    }
  };

  if (!user) {
    return (
      <div className="app-container">
        <h1 className="title">MEDPAT</h1>
        {user === null && <AuthForm notice={notice} onSignedIn={setUser} />}
      </div>
    );
  }

  return (
    <div className="app-container">
      <div className="account-bar">
        <span>{user.email}</span>
        <button className="link-button" onClick={handleSignOut}>
          Sign out
        </button>
      </div>

      <h1 className="title">MEDPAT</h1>

      <UploadForm setReportData={handleReportUpload} />

      {reportData && (
        <div className="card">
          <h2>Uploaded Report</h2>

          <div className="report-info">
            <p>
              <strong>Report ID:</strong> {reportData.report_id}
            </p>

            <p>
              <strong>Filename:</strong> {reportData.filename}
            </p>
          </div>

          <h2>Extracted Lab Values</h2>

          {reportData.extraction_error ? (
            <p className="form-error" role="alert">
              {reportData.extraction_error}
            </p>
          ) : (
            !hasLabs && (
              <p className="prediction-note">
                No lab values were found in this report.
              </p>
            )
          )}

          {hasLabs && (
            <p className="prediction-note">
              Check these against your report. Values can be misread,
              especially from scans and photos.
            </p>
          )}

          <div className="labs-grid">
            {reportData.extracted_values?.map((lab, index) => (
              <div key={index} className="lab-card">
                <span className="lab-name">
                  {lab.normalized_name || lab.raw_name}
                </span>

                <span className="lab-value">
                  {lab.value} {lab.unit}
                </span>
              </div>
            ))}
          </div>

          <hr />

          <QuestionForm reportId={reportData.report_id} />

          {hasLabs && (
            <>
              <hr />

              <PredictionForm
                reportId={reportData.report_id}
                setPrediction={setPrediction}
              />
            </>
          )}

          {prediction && (
            <div className="prediction-card">
              <h2>Results</h2>

              <p className="prediction-note">
                Educational estimates, not a diagnosis. The percentages come
                from small models, and a low score does not rule anything out.
              </p>

              <div className="risk-item">
                <strong>Diabetes Risk</strong>
                <span>{formatRisk(prediction.diabetes_risk, "HbA1c or glucose")}</span>
              </div>

              <div className="risk-item">
                <strong>Hypertension Risk</strong>
                <span>{formatRisk(prediction.hypertension_risk)}</span>
              </div>

              <div className="risk-item">
                <strong>Kidney Function</strong>
                <span>{formatKidney(prediction.kidney)}</span>
              </div>

              {prediction.kidney && (
                <p
                  className={
                    prediction.kidney.outside_range
                      ? "kidney-summary outside-range"
                      : "kidney-summary"
                  }
                >
                  {prediction.kidney.summary}
                </p>
              )}

              {prediction.unusable_labs.length > 0 && (
                <p className="prediction-note">
                  Not used because the unit or value was not recognised:{" "}
                  {prediction.unusable_labs.join(", ")}
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default App;