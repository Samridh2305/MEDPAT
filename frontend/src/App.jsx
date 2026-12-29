import "./App.css";
import { useEffect, useState } from "react";
import api, { SIGNED_OUT_EVENT } from "./api/medpatapi";
import AuthForm from "./components/AuthForm";
import UploadForm from "./components/UploadForm";
import SavedReports from "./components/SavedReports";
import LabCard from "./components/LabCard";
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
  const [reports, setReports] = useState([]);
  const [listError, setListError] = useState("");

  const outsideRange = (reportData?.extracted_values ?? []).filter(
    (lab) => lab.range_status === "low" || lab.range_status === "high"
  ).length;

  const hasLabs = reportData?.extracted_values.length > 0;

  const showReport = (data) => {
    setReportData(data);
    setPrediction(null);
  };

  const loadReports = () =>
    api
      .get("/reports")
      .then((response) => {
        setReports(response.data);
        setListError("");
      })
      .catch(() => setListError("Could not load your saved reports."));

  const handleReportUpload = (data) => {
    showReport(data);
    if (data) loadReports();
  };

  const handleReportDeleted = (reportId) => {
    setReports((current) =>
      current.filter((report) => report.report_id !== reportId)
    );
    if (reportData?.report_id === reportId) showReport(null);
  };

  const showSignIn = (message) => {
    setUser(null);
    setNotice(message);
    setReportData(null);
    setPrediction(null);
    setReports([]);
    setListError("");
  };

  useEffect(() => {
    if (user) loadReports();
  }, [user]);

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

      {listError && <p className="form-error" role="alert">{listError}</p>}

      {reports.length > 0 && (
        <SavedReports
          reports={reports}
          openReportId={reportData?.report_id}
          onOpen={(data) => showReport({ ...data, reopened: true })}
          onDeleted={handleReportDeleted}
        />
      )}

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
                {reportData.reopened
                  ? "This report has no saved lab values. If they could not " +
                    "be read when you uploaded it, delete it and upload it again."
                  : "No lab values were found in this report."}
              </p>
            )
          )}

          {hasLabs && (
            <p className="prediction-note">
              Check these against your report. Values can be misread,
              especially from scans and photos.
            </p>
          )}

          {outsideRange > 0 && (
            <p className="range-summary">
              {outsideRange} of {reportData.extracted_values.length} results{" "}
              {outsideRange === 1 ? "is" : "are"} outside the range printed on
              this report. That does not always mean something is wrong: ask
              your doctor what it means for you.
            </p>
          )}

          <div className="labs-grid">
            {reportData.extracted_values?.map((lab, index) => (
              <LabCard key={index} lab={lab} />
            ))}
          </div>

          <hr />

          <QuestionForm key={reportData.report_id} reportId={reportData.report_id} />

          {hasLabs && (
            <>
              <hr />

              <PredictionForm
                key={reportData.report_id}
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