<?php
declare(strict_types=1);

// Three-panel admin dashboard.
//
// Auth: behind HTTP basic auth via .htpasswd (.htaccess in this folder).
// All POST actions go to this same file with ?action=...
//
// Panels:
//   1. Page-gating toggles (rewrites pages-config.php)
//   2. Pending requests (approve / reject)
//   3. Active and recent access (extend / revoke)

require_once __DIR__ . '/db.php';
require_once __DIR__ . '/_layout.php';

session_start();

// Defense in depth: even with .htaccess, refuse to render if no auth was set.
// Apache's basic-auth strips REMOTE_USER if the user passed; this just keeps
// dev/local previews from accidentally exposing the dashboard.
if (empty($_SERVER['REMOTE_USER']) && empty($_SERVER['PHP_AUTH_USER'])) {
  // In dev (no .htpasswd configured) this trips; document the expectation.
  // Don't hard-block here — Apache .htaccess is the real gate. But log it.
  error_log('[admin.php] served without REMOTE_USER; ensure .htaccess basic auth is active');
}

// CSRF: every mutating action includes a token tied to the basic-auth user.
function csrf_token(): string {
  $user = $_SERVER['REMOTE_USER'] ?? $_SERVER['PHP_AUTH_USER'] ?? 'anon';
  $salt = 'daveo-access-2026';
  return hash_hmac('sha256', $user, $salt);
}
function csrf_check(): bool {
  return hash_equals(csrf_token(), (string)($_POST['_csrf'] ?? ''));
}

$flash = null;

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
  if (!csrf_check()) {
    $flash = ['error', 'Bad CSRF token. Reload and retry.'];
  } else {
    $action = $_POST['action'] ?? '';

    try {
      switch ($action) {

        case 'toggle_page':
          $type = $_POST['type'] ?? '';
          $slug = $_POST['slug'] ?? '';
          $cfg = pages_config();
          $changed = false;
          foreach ($cfg as &$p) {
            if ($p['type'] === $type && $p['slug'] === $slug) {
              $p['gated'] = !$p['gated'];
              $changed = true;
              $flash = ['ok', "{$p['title']} is now " . ($p['gated'] ? 'gated' : 'public')];
              break;
            }
          }
          unset($p);
          if ($changed) pages_config_save($cfg);
          break;

        case 'approve':
          $req_id = (int)($_POST['request_id'] ?? 0);
          $days   = max(1, min(365, (int)($_POST['days'] ?? 7)));
          $stmt = db()->prepare('SELECT * FROM requests WHERE id = ? AND status = "pending" LIMIT 1');
          $stmt->execute([$req_id]);
          $req = $stmt->fetch();
          if ($req !== false) {
            $token   = generate_token();
            $expires = now() + ($days * 86400);

            db()->prepare('INSERT INTO tokens (request_id, token, expires_at, revoked, created_at) VALUES (?, ?, ?, 0, ?)')
                ->execute([$req['id'], $token, $expires, now()]);

            db()->prepare('UPDATE requests SET status = "approved", updated_at = ? WHERE id = ?')
                ->execute([now(), $req['id']]);

            // Email the requester with the one-click link.
            $url = "https://[architect-domain.tld]/access/verify.php?key={$token}";

            $body  = "Hi " . trim(strtok($req['name'], ' ')) . ",\n\n";
            $body .= "You're approved to view the full case studies and About / Skills detail on [architect-domain.tld].\n\n";
            $body .= "One-click access (valid for {$days} day" . ($days === 1 ? '' : 's') . "):\n{$url}\n\n";
            $body .= "Tap the link from any device. It sets a small access cookie and you're in. ";
            $body .= "If the link is forwarded, anyone using it shares the same access window — let me know if you'd like a fresh link issued to a different person.\n\n";
            $body .= "Reply to this email if you have questions; replies route to my personal inbox.\n\n";
            $body .= "— [ARCHITECT_NAME]\n";

            $headers  = "From: [architect-contact-email]\r\n";
            $headers .= "Reply-To: [architect-email]\r\n";
            $headers .= "Content-Type: text/plain; charset=UTF-8\r\n";

            @mail($req['email'], "Your [architect-domain.tld] access link", $body, $headers);

            $flash = ['ok', "Approved {$req['name']} — link emailed, valid {$days}d."];
          }
          break;

        case 'reject':
          $req_id = (int)($_POST['request_id'] ?? 0);
          db()->prepare('UPDATE requests SET status = "rejected", updated_at = ? WHERE id = ? AND status = "pending"')
              ->execute([now(), $req_id]);
          $flash = ['ok', 'Request rejected.'];
          break;

        case 'extend':
          $token_id = (int)($_POST['token_id'] ?? 0);
          $days     = max(1, min(365, (int)($_POST['days'] ?? 7)));
          $stmt = db()->prepare('SELECT expires_at FROM tokens WHERE id = ? LIMIT 1');
          $stmt->execute([$token_id]);
          $t = $stmt->fetch();
          if ($t !== false) {
            $base = max((int)$t['expires_at'], now());
            $new  = $base + ($days * 86400);
            db()->prepare('UPDATE tokens SET expires_at = ?, revoked = 0 WHERE id = ?')
                ->execute([$new, $token_id]);
            $flash = ['ok', "Extended by {$days}d."];
          }
          break;

        case 'revoke':
          $token_id = (int)($_POST['token_id'] ?? 0);
          db()->prepare('UPDATE tokens SET revoked = 1 WHERE id = ?')->execute([$token_id]);
          $flash = ['ok', 'Token revoked.'];
          break;
      }
    } catch (Throwable $e) {
      error_log('[admin.php] ' . $e->getMessage());
      $flash = ['error', 'Action failed: ' . $e->getMessage()];
    }
  }

  // Post-redirect-get to avoid resubmits on refresh.
  if ($flash) {
    $_SESSION['flash'] = $flash;
  }
  header('Location: /access/admin.php');
  exit;
}

if (!empty($_SESSION['flash'])) {
  $flash = $_SESSION['flash'];
  unset($_SESSION['flash']);
}

// --- Read panels ---

$pages_cfg = pages_config();

$pending = db()->query('
  SELECT * FROM requests WHERE status = "pending" ORDER BY created_at ASC
')->fetchAll();

$active = db()->query('
  SELECT
    r.id        AS request_id,
    r.name, r.email, r.company, r.status,
    t.id        AS token_id,
    t.expires_at, t.revoked, t.created_at AS approved_at,
    (SELECT MAX(v.created_at) FROM views v WHERE v.token_id = t.id) AS last_activity
  FROM requests r
  LEFT JOIN tokens t ON t.request_id = r.id
  WHERE r.status IN ("approved", "rejected")
  ORDER BY t.created_at DESC, r.updated_at DESC
')->fetchAll();

function fmt_ts(?int $ts): string {
  if (!$ts) return '—';
  return date('Y-m-d H:i', $ts);
}
function row_status(array $row): string {
  if ($row['status'] === 'rejected') return 'rejected';
  if ((int)$row['revoked'] === 1)    return 'revoked';
  if ((int)$row['expires_at'] < time()) return 'expired';
  return 'approved';
}

layout_head('Admin', 'Access-control dashboard');
$csrf = csrf_token();
?>

<section class="section access-section admin-dash">
  <div class="admin-head">
    <div class="eyebrow"><span class="tick"></span><span>Admin</span></div>
    <h1>Access <span class="accent">dashboard</span></h1>
  </div>

  <?php if ($flash): ?>
    <div class="flash flash-<?= htmlspecialchars($flash[0], ENT_QUOTES, 'UTF-8') ?>">
      <?= htmlspecialchars($flash[1], ENT_QUOTES, 'UTF-8') ?>
    </div>
  <?php endif; ?>

  <!-- Panel 1: page gating -->
  <details class="admin-panel" open>
    <summary><h2>Gated pages <span class="count">(<?= count($pages_cfg) ?>)</span></h2></summary>
    <table class="admin-table">
      <thead><tr><th>Type</th><th>Title</th><th>Slug</th><th>State</th><th></th></tr></thead>
      <tbody>
      <?php foreach ($pages_cfg as $p): ?>
        <tr>
          <td><?= htmlspecialchars($p['type'], ENT_QUOTES, 'UTF-8') ?></td>
          <td><?= htmlspecialchars($p['title'], ENT_QUOTES, 'UTF-8') ?></td>
          <td><code><?= htmlspecialchars($p['slug'], ENT_QUOTES, 'UTF-8') ?></code></td>
          <td><span class="pill pill-<?= $p['gated'] ? 'gated' : 'public' ?>"><?= $p['gated'] ? 'gated' : 'public' ?></span></td>
          <td>
            <form method="POST" style="display:inline">
              <input type="hidden" name="_csrf"  value="<?= $csrf ?>">
              <input type="hidden" name="action" value="toggle_page">
              <input type="hidden" name="type"   value="<?= htmlspecialchars($p['type'], ENT_QUOTES, 'UTF-8') ?>">
              <input type="hidden" name="slug"   value="<?= htmlspecialchars($p['slug'], ENT_QUOTES, 'UTF-8') ?>">
              <button type="submit" class="btn-tiny">make <?= $p['gated'] ? 'public' : 'gated' ?></button>
            </form>
          </td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
  </details>

  <!-- Panel 2: pending requests -->
  <details class="admin-panel" open>
    <summary><h2>Pending requests <span class="count">(<?= count($pending) ?>)</span></h2></summary>
    <?php if (!$pending): ?>
      <p class="empty">No pending requests.</p>
    <?php else: ?>
      <table class="admin-table">
        <thead><tr><th>When</th><th>Name</th><th>Email</th><th>Company</th><th>LinkedIn</th><th>Reason</th><th>Approve / reject</th></tr></thead>
        <tbody>
        <?php foreach ($pending as $r): ?>
          <tr id="req-<?= (int)$r['id'] ?>">
            <td><?= fmt_ts((int)$r['created_at']) ?></td>
            <td><?= htmlspecialchars($r['name'], ENT_QUOTES, 'UTF-8') ?></td>
            <td><a href="mailto:<?= htmlspecialchars($r['email'], ENT_QUOTES, 'UTF-8') ?>"><?= htmlspecialchars($r['email'], ENT_QUOTES, 'UTF-8') ?></a></td>
            <td><?= htmlspecialchars($r['company'], ENT_QUOTES, 'UTF-8') ?></td>
            <td>
              <?php if (!empty($r['linkedin_url'])): ?>
                <a href="<?= htmlspecialchars($r['linkedin_url'], ENT_QUOTES, 'UTF-8') ?>" target="_blank" rel="noopener">profile</a>
              <?php else: ?>—<?php endif; ?>
            </td>
            <td class="reason"><?= nl2br(htmlspecialchars((string)$r['reason'], ENT_QUOTES, 'UTF-8')) ?></td>
            <td class="actions">
              <form method="POST" class="inline-form">
                <input type="hidden" name="_csrf"      value="<?= $csrf ?>">
                <input type="hidden" name="action"     value="approve">
                <input type="hidden" name="request_id" value="<?= (int)$r['id'] ?>">
                <input type="number" name="days" value="7" min="1" max="365" title="Days valid" class="days-input">
                <button type="submit" class="btn-tiny btn-approve">approve</button>
              </form>
              <form method="POST" class="inline-form">
                <input type="hidden" name="_csrf"      value="<?= $csrf ?>">
                <input type="hidden" name="action"     value="reject">
                <input type="hidden" name="request_id" value="<?= (int)$r['id'] ?>">
                <button type="submit" class="btn-tiny btn-reject" onclick="return confirm('Reject this request?')">reject</button>
              </form>
            </td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
    <?php endif; ?>
  </details>

  <!-- Panel 3: active and recent -->
  <details class="admin-panel" open>
    <summary><h2>Active and recent <span class="count">(<?= count($active) ?>)</span></h2></summary>
    <?php if (!$active): ?>
      <p class="empty">No approvals yet.</p>
    <?php else: ?>
      <table class="admin-table">
        <thead><tr><th>Status</th><th>Name</th><th>Email</th><th>Approved</th><th>Expires</th><th>Last activity</th><th>Extend / revoke</th></tr></thead>
        <tbody>
        <?php foreach ($active as $r): $state = row_status($r); ?>
          <tr>
            <td><span class="pill pill-<?= $state ?>"><?= $state ?></span></td>
            <td><?= htmlspecialchars($r['name'], ENT_QUOTES, 'UTF-8') ?></td>
            <td><?= htmlspecialchars($r['email'], ENT_QUOTES, 'UTF-8') ?></td>
            <td><?= fmt_ts(isset($r['approved_at']) ? (int)$r['approved_at'] : null) ?></td>
            <td><?= fmt_ts(isset($r['expires_at']) ? (int)$r['expires_at'] : null) ?></td>
            <td><?= fmt_ts(isset($r['last_activity']) ? (int)$r['last_activity'] : null) ?></td>
            <td class="actions">
              <?php if (!empty($r['token_id']) && $state !== 'rejected'): ?>
                <form method="POST" class="inline-form">
                  <input type="hidden" name="_csrf"    value="<?= $csrf ?>">
                  <input type="hidden" name="action"   value="extend">
                  <input type="hidden" name="token_id" value="<?= (int)$r['token_id'] ?>">
                  <input type="number" name="days" value="7" min="1" max="365" class="days-input">
                  <button type="submit" class="btn-tiny">extend</button>
                </form>
                <?php if ($state === 'approved'): ?>
                  <form method="POST" class="inline-form">
                    <input type="hidden" name="_csrf"    value="<?= $csrf ?>">
                    <input type="hidden" name="action"   value="revoke">
                    <input type="hidden" name="token_id" value="<?= (int)$r['token_id'] ?>">
                    <button type="submit" class="btn-tiny btn-reject" onclick="return confirm('Revoke this token now?')">revoke</button>
                  </form>
                <?php endif; ?>
              <?php endif; ?>
            </td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
    <?php endif; ?>
  </details>
</section>

<?php
layout_foot();
