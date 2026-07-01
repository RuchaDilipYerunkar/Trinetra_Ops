const TRAFFIC_TAG = "[TRAFFIC ANALYST]";
const SECURITY_TAG = "[SECURITY VALIDATOR]";

/**
 * Splits the council's role-tagged streamed text (see backend/copilot.py)
 * into each agent's message. Works incrementally — safe to call on partial
 * text while streaming.
 */
export function parseCouncilText(fullText) {
  const securityIdx = fullText.indexOf(SECURITY_TAG);

  let traffic = "";
  let security = "";

  if (securityIdx === -1) {
    traffic = fullText.replace(TRAFFIC_TAG, "").trim();
  } else {
    traffic = fullText.slice(0, securityIdx).replace(TRAFFIC_TAG, "").trim();
    security = fullText.slice(securityIdx + SECURITY_TAG.length).trim();
  }

  return { traffic, security };
}

/** Pull the VERDICT line out of the Security Validator's response, if present. */
export function extractVerdict(securityText) {
  const match = securityText.match(/VERDICT:\s*(APPROVED WITH CHANGES|APPROVED|REJECTED)/i);
  return match ? match[1].toUpperCase() : null;
}

/** Pull the FINAL RECOMMENDATION block out of the Security Validator's response. */
export function extractFinalRecommendation(securityText) {
  const match = securityText.match(/FINAL RECOMMENDATION:\s*([\s\S]*)/i);
  return match ? match[1].trim() : null;
}

/** Pull the PREDICTED ISSUE line out of the Traffic Analyst's response. */
export function extractPredictedIssue(trafficText) {
  const match = trafficText.match(/PREDICTED ISSUE:\s*(.+)/i);
  return match ? match[1].trim() : null;
}

/** Pull the CONFIDENCE line out of the Traffic Analyst's response. */
export function extractConfidence(trafficText) {
  const match = trafficText.match(/CONFIDENCE:\s*(Low|Medium|High)/i);
  return match ? match[1] : null;
}

/** Pull the RECOMMENDED FIX block out of the Traffic Analyst's response. */
export function extractRecommendedFix(trafficText) {
  const match = trafficText.match(/RECOMMENDED FIX:\s*([\s\S]*)/i);
  return match ? match[1].trim() : null;
}
