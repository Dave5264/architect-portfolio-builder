<?php
declare(strict_types=1);

require_once __DIR__ . '/db.php';
require_once __DIR__ . '/_layout.php';

// If they still have a non-expired cookie, send them home — nothing to see here.
$cookie = $_COOKIE['daveo_access'] ?? '';
if ($cookie !== '') {
  try {
    $stmt = db()->prepare('SELECT expires_at, revoked FROM tokens WHERE token = ? LIMIT 1');
    $stmt->execute([$cookie]);
    $row = $stmt->fetch();
    if ($row !== false && (int)$row['revoked'] === 0 && (int)$row['expires_at'] >= time()) {
      header('Location: /projects/');
      exit;
    }
  } catch (Throwable $e) {
    // fall through to the expired UI
  }
}

// Clear the stale cookie so nav back to a gated page shows the right state.
setcookie('daveo_access', '', [
  'expires'  => time() - 3600,
  'path'     => '/',
  'httponly' => true,
  'samesite' => 'Lax',
]);

layout_head('Access expired', 'Your access link has expired.');
?>

<section class="section access-section">
  <div class="access-card">
    <div class="eyebrow">
      <span class="tick"></span>
      <span>Access</span>
    </div>
    <h1>Your access has <span class="accent">expired</span>.</h1>
    <p class="lede">
      The link that unlocked the full case studies is no longer valid. To pick up where you left off, request renewed access &mdash; it&rsquo;s usually granted within a day.
    </p>
    <div class="access-actions">
      <a href="/access/request.php?renew=1" class="btn-primary">Request renewed access</a>
      <a href="/projects/" class="btn-secondary">Back to the project grid</a>
    </div>
  </div>
</section>

<?php
layout_foot();
