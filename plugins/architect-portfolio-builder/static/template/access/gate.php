<?php
// Gate include. Sets $has_access for the current request based on:
//   - the page's gated flag in pages-config.php (public pages = always granted)
//   - the access cookie's token, if present (validity, expiry, revocation)
//
// Also exposes:
//   $page_meta   the matching pages-config row (or null)
//   $access_state  'public' | 'granted' | 'expired' | 'revoked' | 'denied'
//
// Logs a view row when access is granted to a gated page.
//
// Usage at the top of a gated page:
//   open PHP, set $GATE_TYPE = 'project' (or 'page'),
//   set $GATE_SLUG = 'project-title-04' (matches a pages-config slug),
//   require __DIR__ . '/../access/gate.php', then close PHP.

declare(strict_types=1);

require_once __DIR__ . '/db.php';

if (!isset($GATE_TYPE) || !isset($GATE_SLUG)) {
  http_response_code(500);
  exit('gate.php included without $GATE_TYPE / $GATE_SLUG');
}

$page_meta    = find_page($GATE_TYPE, $GATE_SLUG);
$has_access   = false;
$access_state = 'denied';

if ($page_meta === null) {
  // Page not registered in config — treat as fully public (defensive).
  $has_access   = true;
  $access_state = 'public';
} elseif (!$page_meta['gated']) {
  $has_access   = true;
  $access_state = 'public';
} else {
  $cookie = $_COOKIE['daveo_access'] ?? '';
  if ($cookie !== '') {
    try {
      $stmt = db()->prepare('SELECT id, expires_at, revoked FROM tokens WHERE token = ? LIMIT 1');
      $stmt->execute([$cookie]);
      $row = $stmt->fetch();

      if ($row !== false) {
        if ((int)$row['revoked'] === 1) {
          $access_state = 'revoked';
        } elseif ((int)$row['expires_at'] < now()) {
          $access_state = 'expired';
        } else {
          $has_access   = true;
          $access_state = 'granted';

          $log = db()->prepare('INSERT INTO views (token_id, page, ip, user_agent, created_at) VALUES (?, ?, ?, ?, ?)');
          $log->execute([
            (int)$row['id'],
            $GATE_TYPE === 'project' ? "projects/{$GATE_SLUG}.php" : "{$GATE_SLUG}.php",
            client_ip(),
            user_agent(),
            now(),
          ]);
        }
      }
    } catch (Throwable $e) {
      // If the DB call fails, fail closed.
      $has_access   = false;
      $access_state = 'denied';
      error_log('[gate.php] ' . $e->getMessage());
    }
  }
}
