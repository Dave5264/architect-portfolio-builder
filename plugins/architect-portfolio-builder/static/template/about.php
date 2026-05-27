<?php
$GATE_TYPE = 'page';
$GATE_SLUG = 'about';
require __DIR__ . '/access/gate.php';
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>About — [ARCHITECT_NAME], [ARCHITECT_CREDENTIAL]</title>
<meta name="description" content="About [ARCHITECT_NAME] — [ROLE_TITLE] based in [CITY], [STATE].">
<link rel="icon" type="image/svg+xml" href="images/graphics/favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="css/styles.css">
<link rel="stylesheet" href="css/styles-about.css">
<?php if (!$has_access): ?>
<link rel="stylesheet" href="css/styles-access.css">
<?php endif; ?>
</head>
<body>

<header class="site-header">
  <div class="header-inner">
    <a href="index.html" class="wordmark">[ARCHITECT_NAME]<span class="ra">, [ARCHITECT_CREDENTIAL]</span></a>
    <nav class="primary-nav">
      <a href="index.html">Work</a>
      <a href="about.php" class="active">About</a>
      <a href="skills.php">Skills</a>
      <a href="contact.html">Contact</a>
    </nav>
  </div>
</header>

<main>

<!-- TOP — portrait + identity (public) -->
<section class="about-top">
  <div class="portrait">
    <img src="images/about/portrait.jpg" alt="[ARCHITECT_NAME]">
  </div>
  <div class="id-block">
    <div class="eyebrow">
      <span class="tick"></span>
      <span>About</span>
      <span>[YEAR]</span>
    </div>
    <h1>[ABOUT_HEADLINE]</h1>
    <p class="role">[ABOUT_ROLE_LINE]</p>
    <div class="meta-row">
      <div class="item"><div class="label">Based in</div><div class="v">[CITY], [STATE]</div></div>
      <div class="item"><div class="label">Role</div><div class="v">[ROLE_TITLE]</div></div>
      <div class="item"><div class="label">Credentials</div><div class="v accent">[CREDENTIALS_INLINE]</div></div>
    </div>
  </div>
</section>

<?php if ($has_access): ?>

<!-- BIO — populated from identity.json / bio.md -->
<section class="about-section">
  <div class="about-section-head">
    <h2>In Practice</h2>
    <span class="meta">Bio</span>
  </div>
  <div class="bio-grid">
    <div class="label">How I work</div>
    <div class="prose">
      [ABOUT_BIO_BODY]
    </div>
  </div>
</section>

<!-- EXPERIENCE — rendered from identity.firms_timeline -->
<section class="about-section">
  <div class="about-section-head">
    <h2>Experience</h2>
    <span class="meta">[EXPERIENCE_RANGE]</span>
  </div>
  [FIRMS_TIMELINE_BLOCK]
</section>

<!-- EDUCATION — rendered from identity.credentials (degree entries) -->
<section class="about-section">
  <div class="about-section-head">
    <h2>Education</h2>
    <span class="meta">[EDUCATION_COUNT]</span>
  </div>
  [EDUCATION_BLOCK]
</section>

<!-- CREDENTIALS — rendered from identity.credentials -->
<section class="about-section">
  <div class="about-section-head">
    <h2>Credentials</h2>
    <span class="meta">[CREDENTIALS_COUNT]</span>
  </div>
  [CREDENTIALS_BLOCK]
</section>

<!-- ACTIVITIES & MEMBERSHIPS — optional, rendered from identity.memberships -->
<section class="about-section">
  <div class="about-section-head">
    <h2>Activities &amp; Memberships</h2>
    <span class="meta">Current</span>
  </div>
  [MEMBERSHIPS_BLOCK]
</section>

<?php elseif ($access_state === 'expired'): ?>

<section class="about-section">
  <div class="gated-card expired">
    <div class="eyebrow">Access expired</div>
    <h2>Your access has expired.</h2>
    <p>The link that unlocked my bio, experience, education, credentials, and memberships is no longer valid. Renewal is usually granted within a day.</p>
    <div class="access-actions">
      <a href="/access/request.php?renew=1" class="btn-primary">Request renewed access</a>
      <a href="https://linkedin.com/in/[architect-linkedin]" target="_blank" rel="noopener" class="btn-secondary">View LinkedIn instead</a>
    </div>
  </div>
</section>

<?php else: ?>

<section class="about-section">
  <div class="gated-card">
    <div class="eyebrow">Gated content</div>
    <h2>The full About page is by request.</h2>
    <p>My bio, work history, education, active credentials, and memberships are visible to viewers I&rsquo;ve approved. Most of the same content is on LinkedIn if you&rsquo;d rather not wait.</p>
    <div class="access-actions">
      <a href="/access/request.php" class="btn-primary">Request access</a>
      <a href="https://linkedin.com/in/[architect-linkedin]" target="_blank" rel="noopener">linkedin.com/in/[architect-linkedin]</a>
    </div>
  </div>
</section>

<?php endif; ?>

</main>

<!-- FOOTER (public) -->
<footer id="contact" class="site-footer">
  <div class="footer-cta">
    <div class="cta-text">
      <h2 class="cta-headline">[CTA_HEADLINE]</h2>
      <p class="cta-sub">[CTA_SUBLINE]</p>
    </div>
    <div class="cta-channels">
      <div class="channel">
        <span class="channel-label">Contact</span>
        <a href="contact.html">Send a message &rarr;</a>
      </div>
      <div class="channel">
        <span class="channel-label">LinkedIn</span>
        <a href="https://linkedin.com/in/[architect-linkedin]" target="_blank" rel="noopener">linkedin.com/in/[architect-linkedin]</a>
      </div>
      <div class="channel">
        <span class="channel-label">Based in</span>
        <span>[CITY], [STATE]</span>
      </div>
    </div>
  </div>
  <div class="footer-bar">
    <span>[FOOTER_COPYRIGHT]</span>
    <span class="footer-meta">[CITY], [STATE] &nbsp;&middot;&nbsp; [architect-domain.tld]</span>
  </div>
</footer>

</body>
</html>
