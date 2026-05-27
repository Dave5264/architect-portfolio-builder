<?php
declare(strict_types=1);

require_once __DIR__ . '/db.php';
require_once __DIR__ . '/_layout.php';

$errors    = [];
$submitted = false;
$values    = ['name' => '', 'email' => '', 'company' => '', 'linkedin_url' => '', 'reason' => ''];

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
  foreach (array_keys($values) as $f) {
    $values[$f] = trim((string)($_POST[$f] ?? ''));
  }
  // Honeypot — left blank by humans, often filled by bots.
  $hp = trim((string)($_POST['hp_url'] ?? ''));
  if ($hp !== '') {
    // Pretend success; drop silently.
    $submitted = true;
  } else {
    if ($values['name']    === '') $errors['name']    = 'Required';
    if ($values['email']   === '' || !filter_var($values['email'], FILTER_VALIDATE_EMAIL)) $errors['email'] = 'A valid email is required';
    if ($values['company'] === '') $errors['company'] = 'Required';
    if (strlen($values['name']) > 200)    $errors['name']    = 'Too long';
    if (strlen($values['email']) > 200)   $errors['email']   = 'Too long';
    if (strlen($values['company']) > 200) $errors['company'] = 'Too long';
    if (strlen($values['linkedin_url']) > 500) $errors['linkedin_url'] = 'Too long';
    if (strlen($values['reason']) > 2000) $errors['reason']  = 'Please keep it under 2000 characters';

    if (!$errors) {
      try {
        $stmt = db()->prepare('
          INSERT INTO requests (name, email, company, linkedin_url, reason, status, created_at, updated_at)
          VALUES (?, ?, ?, ?, ?, "pending", ?, ?)
        ');
        $now = now();
        $stmt->execute([
          $values['name'],
          $values['email'],
          $values['company'],
          $values['linkedin_url'] !== '' ? $values['linkedin_url'] : null,
          $values['reason']       !== '' ? $values['reason']       : null,
          $now,
          $now,
        ]);

        $id = (int)db()->lastInsertId();

        $subject = '[[architect-domain.tld]] New access request';
        $body  = "A new request for gated content access:\n\n";
        $body .= "Name:     {$values['name']}\n";
        $body .= "Email:    {$values['email']}\n";
        $body .= "Company:  {$values['company']}\n";
        if ($values['linkedin_url'] !== '') $body .= "LinkedIn: {$values['linkedin_url']}\n";
        if ($values['reason']       !== '') $body .= "Reason:   {$values['reason']}\n";
        $body .= "\nReview / approve: https://[architect-domain.tld]/access/admin.php#req-{$id}\n";

        $headers  = "From: [architect-contact-email]\r\n";
        $headers .= "Reply-To: {$values['email']}\r\n";
        $headers .= "Content-Type: text/plain; charset=UTF-8\r\n";

        @mail('[architect-email]', $subject, $body, $headers);

        $submitted = true;
      } catch (Throwable $e) {
        error_log('[request.php] ' . $e->getMessage());
        $errors['_form'] = 'Something went wrong submitting your request. Please try again in a moment.';
      }
    }
  }
}

$is_renew  = isset($_GET['renew']);
$bad_key   = isset($_GET['bad_key']);

layout_head($is_renew ? 'Request renewed access' : 'Request access', 'Request access to the full case studies.');
?>

<section class="section access-section">
  <div class="access-card">
    <?php if ($submitted): ?>
      <div class="eyebrow"><span class="tick"></span><span>Request received</span></div>
      <h1>Thanks &mdash; <span class="accent">request received</span>.</h1>
      <p class="lede">
        Your request is in. I review these personally, usually within a business day. If approved, you&rsquo;ll receive an email with a one-click link to unlock the full case studies.
      </p>
      <p class="note-secondary">
        Heads up &mdash; the approval email occasionally lands in spam or promotions folders.
        If you don&rsquo;t see it after a day, check there before re-submitting.
      </p>
      <div class="access-actions">
        <a href="/projects/" class="btn-secondary">Back to the project grid</a>
      </div>
    <?php else: ?>
      <div class="eyebrow">
        <span class="tick"></span>
        <span><?= $is_renew ? 'Renew access' : 'Request access' ?></span>
      </div>
      <h1>
        <?php if ($is_renew): ?>
          Renew your <span class="accent">access</span>.
        <?php else: ?>
          Full case studies <span class="accent">by request</span>.
        <?php endif; ?>
      </h1>
      <p class="lede">
        Project narratives, deliverables galleries, and the full About / Skills content are visible to viewers I&rsquo;ve approved. A short note about yourself is plenty &mdash; I read every request personally.
      </p>

      <?php if ($bad_key): ?>
        <div class="form-error _form">That access link is invalid or has been revoked. Please request a fresh one below.</div>
      <?php endif; ?>
      <?php if (!empty($errors['_form'])): ?>
        <div class="form-error _form"><?= htmlspecialchars($errors['_form'], ENT_QUOTES, 'UTF-8') ?></div>
      <?php endif; ?>

      <form method="POST" action="/access/request.php<?= $is_renew ? '?renew=1' : '' ?>" novalidate class="access-form">
        <div class="form-row">
          <div class="form-field">
            <label for="name">Name <span class="req">*</span></label>
            <input type="text" id="name" name="name" required maxlength="200" value="<?= htmlspecialchars($values['name'], ENT_QUOTES, 'UTF-8') ?>">
            <?php if (!empty($errors['name'])): ?><span class="field-error"><?= $errors['name'] ?></span><?php endif; ?>
          </div>
          <div class="form-field">
            <label for="email">Email <span class="req">*</span></label>
            <input type="email" id="email" name="email" required maxlength="200" value="<?= htmlspecialchars($values['email'], ENT_QUOTES, 'UTF-8') ?>">
            <?php if (!empty($errors['email'])): ?><span class="field-error"><?= $errors['email'] ?></span><?php endif; ?>
          </div>
        </div>

        <div class="form-field">
          <label for="company">Company <span class="req">*</span></label>
          <input type="text" id="company" name="company" required maxlength="200" value="<?= htmlspecialchars($values['company'], ENT_QUOTES, 'UTF-8') ?>">
          <?php if (!empty($errors['company'])): ?><span class="field-error"><?= $errors['company'] ?></span><?php endif; ?>
        </div>

        <div class="form-field">
          <label for="linkedin_url">LinkedIn profile <span class="opt">(optional)</span></label>
          <input type="url" id="linkedin_url" name="linkedin_url" maxlength="500" placeholder="https://linkedin.com/in/&hellip;" value="<?= htmlspecialchars($values['linkedin_url'], ENT_QUOTES, 'UTF-8') ?>">
        </div>

        <div class="form-field">
          <label for="reason">One-line reason <span class="opt">(optional)</span></label>
          <textarea id="reason" name="reason" maxlength="2000" rows="3"><?= htmlspecialchars($values['reason'], ENT_QUOTES, 'UTF-8') ?></textarea>
        </div>

        <!-- Honeypot — humans leave this blank -->
        <div class="hp-field" aria-hidden="true">
          <label for="hp_url">Don&rsquo;t fill this in</label>
          <input type="text" id="hp_url" name="hp_url" tabindex="-1" autocomplete="off">
        </div>

        <p class="disclosure">Access to gated content may be logged for portfolio management.</p>

        <div class="form-foot">
          <button type="submit" class="btn-primary">
            <span>Request access</span>
            <span class="arr">&rarr;</span>
          </button>
        </div>
      </form>
    <?php endif; ?>
  </div>
</section>

<?php
layout_foot();
