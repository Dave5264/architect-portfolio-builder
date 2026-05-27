<?php
// Shared layout helpers for the access/* pages.
// Mirrors the existing site's head/nav/footer so the gating UI feels native.

declare(strict_types=1);

function layout_head(string $title, string $description = ''): void {
  $t  = htmlspecialchars($title, ENT_QUOTES, 'UTF-8');
  $d  = htmlspecialchars($description, ENT_QUOTES, 'UTF-8');
  ?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex,nofollow">
<title><?= $t ?> &mdash; [ARCHITECT_NAME], RA</title>
<?php if ($d !== ''): ?><meta name="description" content="<?= $d ?>"><?php endif; ?>
<link rel="icon" type="image/svg+xml" href="/images/graphics/favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/styles.css">
<link rel="stylesheet" href="/css/styles-access.css">
</head>
<body>

<header class="site-header">
  <div class="header-inner">
    <a href="/index.html" class="wordmark">[ARCHITECT_NAME]<span class="ra">, RA</span></a>
    <nav class="primary-nav">
      <a href="/index.html">Work</a>
      <a href="/about.php">About</a>
      <a href="/skills.php">Skills</a>
      <a href="/contact.html">Contact</a>
    </nav>
  </div>
</header>

<main>
  <?php
}

function layout_foot(): void {
  ?>
</main>

<footer class="site-footer">
  <div class="footer-bar">
    <span>&copy; 2026 [ARCHITECT_NAME], RA</span>
    <span class="footer-meta">[CITY_BASE], [STATE] &nbsp;&middot;&nbsp; [architect-domain.tld]</span>
  </div>
</footer>

</body>
</html>
  <?php
}
