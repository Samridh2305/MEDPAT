import "./App.css";
import { useState } from "react";
import UploadForm from "./components/UploadForm";
import QuestionForm from "./components/QuestionForm";
import PredictionForm from "./components/PredictionForm";

function formatRisk(risk, neededLabs) {
  return risk === null ? `Needs ${neededLabs}` : `${risk}%`;
}

function App() {
  const [reportData, setReportData] = useState(null);
  const [prediction, setPrediction] = useState(null);

  const handleReportUpload = (data) => {
    setReportData(data);
    setPrediction(null);
  };

  return (
    <div className="app-container">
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

          <hr />

          <PredictionForm
            reportId={reportData.report_id}
            setPrediction={setPrediction}
          />

          {prediction && (
            <div className="prediction-card">
              <h2>Disease Prediction</h2>

              <p className="prediction-note">
                A rough estimate from a small educational model, not a
                diagnosis. A low score does not rule anything out.
              </p>

              <div className="risk-item">
                <strong>Diabetes Risk</strong>
                <span>{formatRisk(prediction.diabetes_risk, "HbA1c or glucose")}</span>
              </div>

              <div className="risk-item">
                <strong>Kidney Risk</strong>
                <span>{formatRisk(prediction.kidney_risk, "creatinine")}</span>
              </div>

              <div className="risk-item">
                <strong>Hypertension Risk</strong>
                <span>{formatRisk(prediction.hypertension_risk)}</span>
              </div>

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