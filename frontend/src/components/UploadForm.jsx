import { useState } from "react";
import api from "../api/medpatapi";

// Keep in step with medpat/report_parser.py, which has the final say
const FILE_TYPES = [".pdf", ".png", ".jpg", ".jpeg", ".txt"];
const MAX_UPLOAD_MB = 10;

function fileProblem(file) {
  if (!file) return "Choose a file first.";

  if (!FILE_TYPES.some((type) => file.name.toLowerCase().endsWith(type))) {
    return "This file type is not supported. Upload a PDF, PNG, JPG or TXT file.";
  }

  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
    return `This file is too large. The limit is ${MAX_UPLOAD_MB} MB.`;
  }

  return "";
}

function errorMessage(error) {
  if (!error.response) return "Upload failed. Is the backend running?";

  const detail = error.response.data?.detail;
  return typeof detail === "string" ? detail : "Upload failed. Please try again.";
}

function UploadForm({ setReportData }) {
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleUpload = async () => {
    const problem = fileProblem(file);
    setError(problem);
    if (problem) return;

    const formData = new FormData();
    formData.append("file", file);

    try {
      setLoading(true);
      // Clear the previous report, so it is not mistaken for this one
      setReportData(null);

      const response = await api.post("/reports", formData);

      setReportData(response.data);
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2>Upload Report</h2>

      <p className="upload-hint">
        PDF, PNG, JPG or TXT, up to {MAX_UPLOAD_MB} MB
      </p>

      <input
        type="file"
        aria-label="Report file"
        accept={FILE_TYPES.join(",")}
        onChange={(e) => {
          setFile(e.target.files[0]);
          setError("");
        }}
      />

      <button onClick={handleUpload} disabled={loading}>
        {loading ? "Uploading..." : "Upload"}
      </button>

      {error && <p className="form-error" role="alert">{error}</p>}
    </div>
  );
}

export default UploadForm;
