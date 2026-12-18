const HEADERS = [
  "Timestamp UTC",
  "Name",
  "Email",
  "Phone",
  "Service",
  "Details",
];

function doPost(e) {
  const properties = PropertiesService.getScriptProperties();
  const expectedSecret = properties.getProperty("SHEETS_SHARED_SECRET");
  const spreadsheetId = properties.getProperty("SPREADSHEET_ID");

  if (!expectedSecret || !spreadsheetId || !e || !e.postData) {
    return jsonOutput({ ok: false });
  }

  let payload;
  try {
    payload = JSON.parse(e.postData.contents);
  } catch (error) {
    return jsonOutput({ ok: false });
  }

  if (
    !payload ||
    typeof payload !== "object" ||
    payload.secret !== expectedSecret ||
    !payload.submission ||
    typeof payload.submission !== "object" ||
    typeof payload.timestamp !== "string"
  ) {
    return jsonOutput({ ok: false });
  }

  const submission = payload.submission;
  const fields = ["name", "email", "phone", "service", "message"];
  if (fields.some((field) => typeof submission[field] !== "string")) {
    return jsonOutput({ ok: false });
  }

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const sheet = SpreadsheetApp.openById(spreadsheetId).getSheets()[0];
    if (sheet.getLastRow() === 0) {
      sheet.appendRow(HEADERS);
    }
    sheet.appendRow([
      safeCell(payload.timestamp),
      safeCell(submission.name),
      safeCell(submission.email),
      safeCell(submission.phone),
      safeCell(submission.service),
      safeCell(submission.message),
    ]);
  } finally {
    lock.releaseLock();
  }

  return jsonOutput({ ok: true });
}

function safeCell(value) {
  const text = String(value == null ? "" : value);
  return /^[\s]*[=+\-@]/.test(text) ? "'" + text : text;
}

function jsonOutput(value) {
  return ContentService.createTextOutput(JSON.stringify(value))
    .setMimeType(ContentService.MimeType.JSON);
}
