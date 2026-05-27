<?php
// Handles the one-click tokenized URL from the approval email.
// URL shape: /access/verify.php?key=<token>&to=<optional relative path>
//
// - validates the token (exists, not revoked, not expired)
// - sets an HTTP-only cookie with lifetime = token expires_at
// - redirects to ?to= if safe, else to /projects/

declare(strict_types=1);

require_once __DIR__ . '/db.php';

$key = $_GET['key'] ?? '';
$to  = $_GET['to']  ?? '';

if ($key === '' || !preg_match('/^[a-f0-9]{48}$/', $key)) {
  header('Location: /access/request.php?bad_key=1');
  exit;
}

try {
  $stmt = db()->prepare('SELECT id, expires_at, revoked FROM tokens WHERE token = ? LIMIT 1');
  $stmt->execute([$key]);
  $row = $stmt->fetch();
} catch (Throwable $e) {
  error_log('[verify.php] ' . $e->getMessage());
  header('Location: /access/request.php?bad_key=1');
  exit;
}

if ($row === false || (int)$row['revoked'] === 1) {
  header('Location: /access/request.php?bad_key=1');
  exit;
}

if ((int)$row['expires_at'] < time()) {
  header('Location: /access/expired.php');
  exit;
}

$secure = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off');

setcookie('daveo_access', $key, [
  'expires'  => (int)$row['expires_at'],
  'path'     => '/',
  'secure'   => $secure,
  'httponly' => true,
  'samesite' => 'Lax',
]);

// Only honor ?to= if it's a same-origin relative path. Otherwise default
// to the all-projects grid.
$dest = '/projects/';
if ($to !== '' && $to[0] === '/' && !str_starts_with($to, '//') && strpos($to, "\n") === false && strpos($to, "\r") === false) {
  $dest = $to;
}

header('Location: ' . $dest);
exit;
