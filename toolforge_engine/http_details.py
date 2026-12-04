"""D-05 HTTP family expansion: per-code causes, server-specific fixes, and client handling.

Every entry is written for its own status code so each page carries its own content (R-01, R-03).
Facts: RFC 9110 section numbers (RFC 6585 for 429) and the RFC 9110 15.1 list of codes that are
heuristically cacheable (200, 203, 204, 206, 300, 301, 308, 404, 405, 410, 414, 501).
"""
from __future__ import annotations

HEURISTIC_CACHEABLE = {"200", "203", "204", "206", "300", "301", "308", "404", "405", "410", "414", "501"}

# code -> spec, retry (automatic retry advice), causes [..], fixes [(where, text)], client
HTTP_DETAILS: dict[str, dict] = {
    "200": {
        "spec": "RFC 9110, section 15.3.1", "retry": "Not needed",
        "causes": [
            "A GET found the resource and the body holds it.",
            "A POST finished its work and the server chose to describe the result in the body instead of using 201.",
            "An error page served with 200 by mistake, often called a soft 404, which search engines treat as thin content.",
        ],
        "fixes": [
            ("Soft 404 check", "Request a URL that cannot exist on your site. If it answers 200, configure the framework's not-found route to send 404."),
            ("Nginx", "A <code>try_files $uri /index.html;</code> rule turns every missing path into 200. Keep it for SPA routes only and add <code>=404</code> as the last fallback elsewhere."),
            ("Express", "Make the final middleware call <code>res.status(404)</code>; without it a catch-all render returns 200."),
            ("Caching", "Send <code>Cache-Control</code> and an <code>ETag</code> so repeat visits can come back as 304 instead of a full 200."),
        ],
        "client": "Parse the body according to <code>Content-Type</code>. A 200 with an error message inside the JSON is an API design problem; check a status field before trusting the payload.",
    },
    "201": {
        "spec": "RFC 9110, section 15.3.2", "retry": "No, a repeat may create a duplicate",
        "causes": [
            "A POST to a collection such as <code>/users</code> stored a new record.",
            "A PUT to a URL that did not exist yet created it there.",
            "An upload endpoint saved a file and assigned it an ID.",
        ],
        "fixes": [
            ("Location header", "Return <code>Location: /users/42</code> pointing at the new resource so clients do not have to guess the ID."),
            ("Body", "Include the created object, with server-set fields like <code>id</code> and <code>created_at</code>, to save the client a follow-up GET."),
            ("Express", "<code>res.status(201).location(url).json(obj)</code> sets both in one chain."),
            ("Duplicates", "Accept an <code>Idempotency-Key</code> header and return the first result when the same key arrives twice."),
        ],
        "client": "Read the new ID from the body or the <code>Location</code> header. If a timeout hides whether the create worked, look the record up before you POST again.",
    },
    "204": {
        "spec": "RFC 9110, section 15.3.5", "retry": "Safe for DELETE and PUT, which are idempotent",
        "causes": [
            "A DELETE removed the resource and there is nothing to return.",
            "PUT or PATCH requests that save changes without echoing the object back.",
            "A CORS preflight OPTIONS request was answered without a body.",
        ],
        "fixes": [
            ("Fetch API", "Check <code>response.status === 204</code> before calling <code>response.json()</code>, which throws on an empty body."),
            ("Axios", "The <code>data</code> field is an empty string on 204; guard any code that expects an object."),
            ("Server", "Do not send a body or a <code>Content-Length</code> greater than zero with 204; some proxies close the connection when you do."),
            ("Design choice", "If the client needs the updated object, return 200 with the body instead of 204."),
        ],
        "client": "Treat 204 as success with no data. Update local state from what you sent, since the server will not send it back.",
    },
    "301": {
        "spec": "RFC 9110, section 15.4.2", "retry": "The client follows Location automatically",
        "causes": [
            "A page moved to a new URL and the old one now forwards there.",
            "HTTP to HTTPS or <code>www</code> to bare domain normalisation.",
            "A trailing slash rule, such as <code>/docs</code> to <code>/docs/</code> on static hosts.",
        ],
        "fixes": [
            ("Nginx", "<code>return 301 https://example.com$request_uri;</code> inside the old server block keeps the path and query."),
            ("Apache", "<code>Redirect 301 /old /new</code> in <code>.htaccess</code>, or a <code>RewriteRule</code> with the <code>[R=301,L]</code> flags."),
            ("Chains", "Point internal links and the sitemap at the final URL. Each extra hop adds a round trip and can dilute signals."),
            ("POST requests", "Browsers may turn a POST into a GET after 301. Use 308 when the method must be kept."),
        ],
        "client": "Browsers cache 301 aggressively, sometimes with no expiry. Test redirect changes in a private window, and with curl use <code>-L</code> to follow.",
    },
    "302": {
        "spec": "RFC 9110, section 15.4.3", "retry": "The client follows Location automatically",
        "causes": [
            "A login wall sends anonymous visitors to <code>/login?next=...</code>.",
            "Short promotions or A/B tests that point one URL at another for a while.",
            "A framework default: many <code>redirect()</code> helpers use 302 unless told otherwise.",
        ],
        "fixes": [
            ("Permanent moves", "If the target will never change back, switch to 301 or 308 so search engines move the listing."),
            ("Express", "<code>res.redirect(301, url)</code>; the one-argument form sends 302."),
            ("APIs", "Use 303 See Other after a POST that should land on a GET page, and 307 when the method must stay the same."),
            ("Loops", "A 302 that points at a page which redirects back produces ERR_TOO_MANY_REDIRECTS; check cookie and session conditions on both sides."),
        ],
        "client": "Do not cache the target. Keep requesting the original URL, because the server may stop redirecting at any time.",
    },
    "304": {
        "spec": "RFC 9110, section 15.4.5", "retry": "Not needed",
        "causes": [
            "Your browser sent <code>If-None-Match</code> with an ETag that still matches.",
            "The browser sent <code>If-Modified-Since</code> and the file has not changed since then.",
            "A CDN revalidated its copy against the origin and was told to keep it.",
        ],
        "fixes": [
            ("Stale content", "If users see old files, the ETag did not change with the content. Use hashed file names such as <code>app.3f9a.js</code> for static assets."),
            ("Nginx", "<code>etag on;</code> is the default for static files; dynamic responses need the app to set its own validator."),
            ("Express", "<code>res.json</code> adds a weak ETag by default; <code>app.set('etag', false)</code> turns it off if a proxy mishandles it."),
            ("No body", "A 304 must not carry a body; frameworks drop it, but hand-written handlers sometimes add one."),
        ],
        "client": "The browser serves its cached copy, so your fetch code receives the earlier 200 response. In DevTools the size column shows the small 304 transfer.",
    },
    "400": {
        "spec": "RFC 9110, section 15.5.1", "retry": "No, change the request first",
        "causes": [
            "Malformed JSON, such as a trailing comma or single quotes, in the body.",
            "A missing or wrong <code>Content-Type</code>, so the server cannot parse the body.",
            "Header or cookie size beyond the server limit, which Nginx reports as 400 Request Header Or Cookie Too Large.",
        ],
        "fixes": [
            ("JSON", "Run the body through the JSON formatter on this site; it reports the line and column of the syntax error."),
            ("Nginx", "Raise <code>large_client_header_buffers 4 16k;</code> when large cookies or JWTs trigger the error."),
            ("Express", "<code>express.json()</code> rejects bad JSON with 400; add an error handler that returns the parser message so clients can see it."),
            ("Query strings", "Encode special characters with <code>encodeURIComponent</code>; a raw <code>&amp;</code> or <code>#</code> in a value splits the parameter."),
        ],
        "client": "Log the response body, since most APIs explain which field is wrong. Clearing cookies for the site fixes the header-size variant in a browser.",
    },
    "401": {
        "spec": "RFC 9110, section 15.5.2", "retry": "Only after refreshing the credential",
        "causes": [
            "No <code>Authorization</code> header, or a typo such as <code>Bearer</code> missing.",
            "An expired access token; look at the <code>exp</code> claim with the JWT decoder.",
            "A clock difference between servers, so a fresh token looks not yet valid.",
        ],
        "fixes": [
            ("Header", "Send <code>Authorization: Bearer &lt;token&gt;</code> with one space and no quotes around the token."),
            ("Token refresh", "On 401, call the refresh endpoint once, then replay the request. Stop after one failure to avoid loops."),
            ("Server", "Include <code>WWW-Authenticate</code> in the response so clients learn the scheme and the error, as OAuth 2.0 servers do."),
            ("Clock skew", "Allow 30 to 60 seconds of leeway when validating <code>nbf</code> and <code>exp</code>, and keep NTP running."),
        ],
        "client": "401 means the server does not know who you are. Re-authenticate; changing permissions will not help, which is the difference from 403.",
    },
    "403": {
        "spec": "RFC 9110, section 15.5.4", "retry": "No, the answer will not change",
        "causes": [
            "The user is signed in but the role or scope does not cover this action.",
            "A WAF or bot rule blocked the request, often based on IP, country, or user agent.",
            "File system permissions: the web server user cannot read the file or list the directory.",
        ],
        "fixes": [
            ("Nginx", "A directory without an index file and with <code>autoindex off</code> returns 403; add <code>index.html</code> or fix the path."),
            ("Apache", "Check <code>Require all granted</code> in the matching <code>&lt;Directory&gt;</code> block and that files are readable by the server user."),
            ("Cloud storage", "On S3 or GCS a private object answers 403 instead of 404; check the bucket policy or use a signed URL."),
            ("WAF", "Look up the request ID in the firewall event log before changing application code."),
        ],
        "client": "Ask for the missing permission or scope. Logging in again does not help unless it grants a different role.",
    },
    "404": {
        "spec": "RFC 9110, section 15.5.5", "retry": "No",
        "causes": [
            "A typo or wrong case in the path; Linux hosts and GitHub Pages treat <code>About.html</code> and <code>about.html</code> as different files.",
            "Single-page app routes opened directly, where the host has no file at that path.",
            "A deleted or renamed page that still has links pointing at it.",
        ],
        "fixes": [
            ("GitHub Pages", "Add a <code>404.html</code> at the site root; for SPAs, copy <code>index.html</code> to <code>404.html</code> at build time."),
            ("Nginx", "<code>try_files $uri $uri/ /index.html;</code> serves the app shell for client routes."),
            ("Moved pages", "Answer the old URL with 301 to the new one instead of leaving a 404 that loses visitors."),
            ("APIs", "Distinguish an unknown route from a missing record in the error body so clients can tell a bug from absent data."),
        ],
        "client": "Check the URL first. A 404 that you expected to exist usually means a wrong base path, such as a missing repository name in a project-site URL.",
    },
    "405": {
        "spec": "RFC 9110, section 15.5.6", "retry": "No, use an allowed method",
        "causes": [
            "A form or fetch call uses POST on a route that only defines GET.",
            "Static hosts such as GitHub Pages receiving a POST, which they never accept.",
            "A CORS preflight OPTIONS request reaches a framework that has no OPTIONS handler.",
        ],
        "fixes": [
            ("Allow header", "The server must list the methods it accepts in <code>Allow</code>; read it with <code>curl -i -X OPTIONS</code>."),
            ("Express", "Register the route with the method the client uses, or <code>app.options('*', cors())</code> for preflight."),
            ("Nginx", "Static locations reject POST with 405; send form posts to an application backend instead."),
            ("Trailing slash", "A redirect from <code>/api/items</code> to <code>/api/items/</code> can turn a POST into a GET and land on the wrong handler."),
        ],
        "client": "Compare the method in your code with the API reference. Browsers send OPTIONS on their own for cross-origin requests with custom headers.",
    },
    "408": {
        "spec": "RFC 9110, section 15.5.9", "retry": "Yes, on a new connection",
        "causes": [
            "The client opened a connection and sent the request too slowly, common on mobile networks.",
            "A large upload stalled before the body finished.",
            "Idle keep-alive connections that the server closes with 408 before reuse.",
        ],
        "fixes": [
            ("Nginx", "<code>client_body_timeout</code> and <code>client_header_timeout</code> default to 60 seconds; raise them only for slow upload routes."),
            ("Uploads", "Split large files into chunks or use presigned direct-to-storage uploads so one request never runs long."),
            ("Load balancers", "Match idle timeouts so the balancer closes idle connections before the backend does."),
            ("Monitoring", "A spike of 408s from one region often points at a network problem rather than your code."),
        ],
        "client": "408 is one of the few 4xx codes worth retrying. Retry once with a fresh connection and a backoff delay.",
    },
    "409": {
        "spec": "RFC 9110, section 15.5.10", "retry": "Only after re-reading the current state",
        "causes": [
            "A unique field such as an email or username already exists.",
            "Two users edited the same record and the second save carries an old version number.",
            "A resource is in a state that does not allow the action, such as cancelling a shipped order.",
        ],
        "fixes": [
            ("Optimistic locking", "Send the version or <code>If-Match: \"etag\"</code> with updates, and answer 409 or 412 when it no longer matches."),
            ("Duplicates", "Use an upsert, or return the existing record so the client can decide what to do."),
            ("Error body", "Name the conflicting field and the current value; a bare 409 leaves the user guessing."),
            ("Git hosting APIs", "GitHub answers 409 for merge conflicts and empty repositories, which need a different fix than a duplicate key."),
        ],
        "client": "Fetch the latest version, show the user what changed, and let them merge or overwrite deliberately.",
    },
    "413": {
        "spec": "RFC 9110, section 15.5.14 (Content Too Large)", "retry": "No, shrink the body",
        "causes": [
            "An upload larger than the proxy limit; Nginx allows 1 MB by default.",
            "A base64-encoded image in a JSON body, which grows the payload by about a third.",
            "A serverless platform cap on request size, such as a fixed limit per invocation.",
        ],
        "fixes": [
            ("Nginx", "<code>client_max_body_size 20m;</code> in the server or location block; reload with <code>nginx -s reload</code>."),
            ("Express", "<code>express.json({ limit: '5mb' })</code>; the default is 100 KB."),
            ("Apache", "<code>LimitRequestBody</code> in bytes, set in the virtual host or directory block."),
            ("Architecture", "For large files, have the client upload straight to object storage with a presigned URL and send only the key to the API."),
        ],
        "client": "Compress images before upload and send binary data as multipart form data rather than base64 inside JSON.",
    },
    "422": {
        "spec": "RFC 9110, section 15.5.21 (Unprocessable Content)", "retry": "No, fix the field values",
        "causes": [
            "A required field is missing or has the wrong type, such as a number sent as a string.",
            "A value fails a rule, such as an end date before the start date.",
            "Frameworks like Rails and FastAPI use 422 for every schema validation failure.",
        ],
        "fixes": [
            ("FastAPI", "The response lists each error with <code>loc</code>, <code>msg</code>, and <code>type</code>; <code>loc</code> gives the exact field path."),
            ("Rails", "<code>render json: record.errors, status: :unprocessable_entity</code> returns field-level messages."),
            ("Schema", "Validate on the client with the same JSON Schema the server uses so users see the error before submitting."),
            ("400 or 422", "Use 400 when the body cannot be parsed at all and 422 when it parses but the values are wrong."),
        ],
        "client": "Map each error back to its form field and show the message there instead of a generic failure toast.",
    },
    "429": {
        "spec": "RFC 6585, section 4", "retry": "Yes, after the Retry-After delay",
        "causes": [
            "More requests per minute than the API plan allows.",
            "Many parallel workers sharing one API key.",
            "A retry loop without backoff that multiplies traffic after the first failure.",
        ],
        "fixes": [
            ("Backoff", "Wait <code>Retry-After</code> seconds when present; otherwise double the delay each attempt and add random jitter."),
            ("Nginx", "<code>limit_req zone=api burst=20 nodelay;</code> with <code>limit_req_status 429;</code> answers 429 instead of the default 503."),
            ("Batching", "Combine many small calls into one batch request, and cache responses that do not change."),
            ("Headers", "Read <code>X-RateLimit-Remaining</code> or <code>RateLimit-Remaining</code> and slow down before you reach zero."),
        ],
        "client": "Queue requests on the client and cap concurrency. A cron job that fires on the hour can spread its load with a random start delay.",
    },
    "500": {
        "spec": "RFC 9110, section 15.6.1", "retry": "Once, for idempotent requests",
        "causes": [
            "An unhandled exception in the application code.",
            "A missing environment variable or secret after a deploy.",
            "Database connection failures or query errors that bubble up.",
        ],
        "fixes": [
            ("Logs", "Search the application log for the request time or a request ID; the stack trace names the failing line."),
            ("Express", "Add an error middleware with four arguments, <code>(err, req, res, next)</code>, that logs the error and returns a safe message."),
            ("Config", "Compare environment variables between the working and failing environments; a typo in a key name is a common cause."),
            ("PHP", "A blank 500 page often hides a fatal error; check the PHP-FPM log, not only the web server log."),
        ],
        "client": "Do not show raw stack traces to users. Retry once for GET, and report the request ID to the service owner if it repeats.",
    },
    "502": {
        "spec": "RFC 9110, section 15.6.3", "retry": "Yes, with backoff",
        "causes": [
            "The app process behind the proxy crashed or was killed for using too much memory.",
            "A proxy config that points at the wrong port or socket path.",
            "The upstream closed the connection or sent a malformed response header.",
        ],
        "fixes": [
            ("Nginx", "The error log line <code>connect() failed (111: Connection refused) while connecting to upstream</code> means nothing listens on that port."),
            ("Process", "Check <code>systemctl status</code>, <code>pm2 logs</code>, or container restarts; an out-of-memory kill appears in <code>dmesg</code>."),
            ("Cloudflare", "A Cloudflare-branded 502 page means the origin answered badly; test the origin directly to separate the two."),
            ("Header size", "Large upstream headers can cause 502; raise <code>proxy_buffer_size</code> in Nginx."),
        ],
        "client": "A short burst of 502s during deploys is common. Retry with backoff and alert only when the rate stays high.",
    },
    "503": {
        "spec": "RFC 9110, section 15.6.4", "retry": "Yes, after Retry-After",
        "causes": [
            "Planned maintenance mode during a deploy or migration.",
            "All backend instances failed health checks, so the load balancer has nowhere to send traffic.",
            "Connection or worker pools are full under a traffic spike.",
        ],
        "fixes": [
            ("Maintenance", "Return 503 with <code>Retry-After</code> during downtime; search engines then keep the page instead of dropping it."),
            ("Health checks", "Make the health endpoint cheap and independent of slow dependencies, or one slow database marks every instance down."),
            ("Scaling", "Add instances or workers before peak hours; autoscaling that starts on CPU alone can react too late."),
            ("Kubernetes", "A Service with no ready endpoints returns 503 at the ingress; check <code>kubectl get endpoints</code>."),
        ],
        "client": "Honour <code>Retry-After</code>. Show a short message that the service is busy rather than a generic error.",
    },
    "504": {
        "spec": "RFC 9110, section 15.6.5", "retry": "Only for idempotent requests",
        "causes": [
            "A slow database query or external API call that runs longer than the proxy waits.",
            "Long reports or exports generated inside the request.",
            "A network path between the proxy and the backend dropping packets.",
        ],
        "fixes": [
            ("Nginx", "<code>proxy_read_timeout</code> defaults to 60 seconds. Raising it hides the problem; find the slow call first."),
            ("Background jobs", "Return 202 Accepted with a job ID, run the work in a queue, and let the client poll for the result."),
            ("Database", "Run <code>EXPLAIN</code> on the slow query and add the missing index."),
            ("CDN", "Many CDNs cap origin response time at about 100 seconds regardless of your proxy settings."),
        ],
        "client": "The request may still finish on the server after the 504. Check the result before retrying a payment or other non-idempotent action.",
    },
}

# code -> an example raw response (status line, the headers that matter for this code, short body)
HTTP_EXAMPLES: dict[str, str] = {
    "200": 'HTTP/1.1 200 OK\nContent-Type: application/json\nCache-Control: max-age=60\nETag: "a1b2c3"\n\n{"id": 42, "name": "Ada"}',
    "201": 'HTTP/1.1 201 Created\nLocation: /users/42\nContent-Type: application/json\n\n{"id": 42, "created_at": "2026-12-01T09:00:00Z"}',
    "204": "HTTP/1.1 204 No Content\nDate: Tue, 01 Dec 2026 09:00:00 GMT",
    "301": "HTTP/1.1 301 Moved Permanently\nLocation: https://example.com/new-path\nCache-Control: max-age=31536000",
    "302": "HTTP/1.1 302 Found\nLocation: /login?next=%2Faccount\nCache-Control: no-store",
    "304": 'HTTP/1.1 304 Not Modified\nETag: "a1b2c3"\nCache-Control: max-age=60',
    "400": 'HTTP/1.1 400 Bad Request\nContent-Type: application/json\n\n{"error": "invalid_json", "detail": "Unexpected token } at line 3, column 1"}',
    "401": 'HTTP/1.1 401 Unauthorized\nWWW-Authenticate: Bearer error="invalid_token", error_description="The access token expired"',
    "403": 'HTTP/1.1 403 Forbidden\nContent-Type: application/json\n\n{"error": "insufficient_scope", "required": "repo:write"}',
    "404": 'HTTP/1.1 404 Not Found\nContent-Type: text/html; charset=utf-8\nCache-Control: max-age=600',
    "405": "HTTP/1.1 405 Method Not Allowed\nAllow: GET, HEAD, OPTIONS",
    "408": "HTTP/1.1 408 Request Timeout\nConnection: close",
    "409": 'HTTP/1.1 409 Conflict\nContent-Type: application/json\n\n{"error": "version_mismatch", "current_version": 7}',
    "413": 'HTTP/1.1 413 Content Too Large\nContent-Type: text/html\nConnection: close',
    "422": 'HTTP/1.1 422 Unprocessable Content\nContent-Type: application/json\n\n{"detail": [{"loc": ["body", "email"], "msg": "value is not a valid email address"}]}',
    "429": 'HTTP/1.1 429 Too Many Requests\nRetry-After: 30\nRateLimit-Limit: 100\nRateLimit-Remaining: 0\n\n{"error": "rate_limited"}',
    "500": 'HTTP/1.1 500 Internal Server Error\nContent-Type: application/json\nX-Request-Id: 7f3c9d\n\n{"error": "internal", "request_id": "7f3c9d"}',
    "502": "HTTP/1.1 502 Bad Gateway\nServer: nginx\nContent-Type: text/html",
    "503": "HTTP/1.1 503 Service Unavailable\nRetry-After: 120\nContent-Type: text/html",
    "504": "HTTP/1.1 504 Gateway Timeout\nServer: nginx\nContent-Type: text/html",
}

# a fourth cause for each code, kept separate so the table above stays readable
HTTP_EXTRA_CAUSE: dict[str, str] = {
    "200": "A health check endpoint that always answers 200, even when the database behind it is down, which hides outages from monitors.",
    "201": "A webhook receiver that stores each delivery as a new event and confirms it with 201 so the sender stops retrying.",
    "204": "A tracking or beacon endpoint, such as one that receives <code>navigator.sendBeacon</code> calls, which has nothing useful to send back.",
    "301": "A CMS slug change, where the platform keeps the old address alive by forwarding it to the renamed post.",
    "302": "An OAuth sign-in flow, which bounces the browser between the app and the identity provider several times with temporary redirects.",
    "304": "A service worker or HTTP client library that adds conditional headers on its own, so you see 304s in logs you did not expect.",
    "400": "A request smuggling guard or strict proxy that rejects ambiguous headers, such as both <code>Content-Length</code> and <code>Transfer-Encoding</code> on one request.",
    "401": "A proxy or gateway in front of the API that expects its own credentials, so the token reaches the wrong checker and is rejected before the app sees it.",
    "403": "A CSRF check in frameworks such as Django or Laravel, which answers 403 when a form post arrives without a valid token.",
    "404": "An API that hides records the caller may not see by answering 404 instead of 403, so their existence is not revealed.",
    "405": "A REST route that supports PUT for full replacement but not PATCH for partial updates, or the reverse.",
    "408": "A browser preconnect that opened a socket early and never used it, so the server times the idle connection out. Chrome then retries the real request on a new socket, which is why many 408 lines in access logs never reach a user as an error.",
    "409": "A file or bucket name that is already taken in object storage when the API requires globally unique names.",
    "413": "Very long multipart forms with many attached images, where each file is small but the total body crosses the limit. The limit applies to the whole request, so ten 300 KB photos fail just like one 3 MB photo.",
    "422": "Enum values with the wrong case, such as <code>Active</code> where the schema only lists <code>active</code>.",
    "429": "A shared egress IP, for example in a CI runner or office network, where other users of the same address used up the quota first. Rate limits that count by IP punish everyone behind it, so per-key limits are fairer when you control the API.",
    "500": "A template rendering error, such as a missing variable in a view, which fails only for certain records and is hard to reproduce locally.",
    "502": "A TLS mismatch between proxy and upstream, for example the proxy speaking HTTPS to a backend that only listens for plain HTTP.",
    "503": "A circuit breaker in the app that opens after repeated downstream failures and answers 503 on purpose until the dependency recovers. This protects the failing service from extra load while it restarts.",
    "504": "A serverless function cold start that, added to a slow dependency, pushes the total time past the gateway limit. Keeping a warm instance or moving heavy setup out of the request path shortens the first response.",
}
