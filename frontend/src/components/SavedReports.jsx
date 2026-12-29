import { useState } from "react";
import api from "../api/medpatapi";

function formatDate(value) {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function SavedReports({ reports, openReportId, onOpen, onDeleted }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = async (action, failure) => {
    try {
      setBusy(true);
      setError("");
      await action();
    } catch (error) {
      setError(
        error.response?.status === 404
          ? "This report no longer exists. Reload the page to update the list."
          : failure
      );
    } finally {
      setBusy(false);
    }
  };

  const handleOpen = (report) =>
    run(async () => {
      const response = await api.get(`/reports/${report.report_id}`);
      onOpen(response.data);
    }, "Could not open the report. Please try again.");

  const handleDelete = (report) => {
    const confirmed = window.confirm(
      `Permanently delete "${report.filename}" and its lab values? ` +
        "This cannot be undone."
    );
    if (!confirmed) return;

    run(async () => {
      await api.delete(`/reports/${report.report_id}`);
      onDeleted(report.report_id);
    }, "Could not delete the report. Please try again.");
  };

  return (
    <div className="card">
      <h2>Your Reports</h2>

      <ul className="report-list">
        {reports.map((report) => (
          <li key={report.report_id}>
            <span className="report-name">
              {report.filename}
              <small>{formatDate(report.created_at)}</small>
            </span>

            {report.report_id === openReportId ? (
              <span className="report-open">Viewing</span>
            ) : (
              <button
                className="link-button"
                aria-label={`Open ${report.filename}`}
                disabled={busy}
                onClick={() => handleOpen(report)}
              >
                Open
              </button>
            )}

            <button
              className="link-button danger"
              aria-label={`Delete ${report.filename}`}
              disabled={busy}
              onClick={() => handleDelete(report)}
            >
              Delete
            </button>
          </li>
        ))}
      </ul>

      {error && <p className="form-error" role="alert">{error}</p>}
    </div>
  );
}

export default SavedReports;
