<?php
// Database connection + schema initializer + data-access helpers.
//
// SQLite file lives at data/tokens.sqlite (outside any web-accessible
// path that serves dynamic content — the data/.htaccess denies HTTP).
//
// First call to db() creates the file and tables if missing. Idempotent.

declare(strict_types=1);

function db(): PDO {
  static $pdo = null;
  if ($pdo !== null) return $pdo;

  $path = __DIR__ . '/../data/tokens.sqlite';
  $needs_init = !file_exists($path);

  $pdo = new PDO('sqlite:' . $path);
  $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
  $pdo->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);
  $pdo->exec('PRAGMA foreign_keys = ON');

  if ($needs_init) {
    init_schema($pdo);
    @chmod($path, 0660);
  }
  return $pdo;
}

function init_schema(PDO $pdo): void {
  $pdo->exec("
    CREATE TABLE IF NOT EXISTS requests (
      id           INTEGER PRIMARY KEY AUTOINCREMENT,
      name         TEXT    NOT NULL,
      email        TEXT    NOT NULL,
      company      TEXT    NOT NULL,
      linkedin_url TEXT,
      reason       TEXT,
      status       TEXT    NOT NULL DEFAULT 'pending',
      created_at   INTEGER NOT NULL,
      updated_at   INTEGER NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status);

    CREATE TABLE IF NOT EXISTS tokens (
      id         INTEGER PRIMARY KEY AUTOINCREMENT,
      request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
      token      TEXT    NOT NULL UNIQUE,
      expires_at INTEGER NOT NULL,
      revoked    INTEGER NOT NULL DEFAULT 0,
      created_at INTEGER NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_tokens_request ON tokens(request_id);

    CREATE TABLE IF NOT EXISTS views (
      id         INTEGER PRIMARY KEY AUTOINCREMENT,
      token_id   INTEGER NOT NULL REFERENCES tokens(id) ON DELETE CASCADE,
      page       TEXT    NOT NULL,
      ip         TEXT,
      user_agent TEXT,
      created_at INTEGER NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_views_token ON views(token_id);
    CREATE INDEX IF NOT EXISTS idx_views_created ON views(created_at);
  ");
}

function pages_config(): array {
  static $cfg = null;
  if ($cfg === null) $cfg = require __DIR__ . '/../pages-config.php';
  return $cfg;
}

function pages_config_save(array $cfg): void {
  $path = __DIR__ . '/../pages-config.php';
  $tmp  = $path . '.tmp';

  $rows = [];
  foreach ($cfg as $p) {
    $rows[] = sprintf(
      "  ['type' => %-11s, 'slug' => %-32s, 'title' => %-62s, 'gated' => %s],",
      var_export($p['type'], true),
      var_export($p['slug'], true),
      var_export($p['title'], true),
      $p['gated'] ? 'true' : 'false'
    );
  }

  $body = "<?php\n// Master config — rewritten by access/admin.php toggles.\n// Hand edits are fine; the rewriter preserves the same array shape.\n\nreturn [\n" . implode("\n", $rows) . "\n];\n";

  file_put_contents($tmp, $body, LOCK_EX);
  rename($tmp, $path);
}

function find_page(string $type, string $slug): ?array {
  foreach (pages_config() as $p) {
    if ($p['type'] === $type && $p['slug'] === $slug) return $p;
  }
  return null;
}

function generate_token(): string {
  return bin2hex(random_bytes(24));
}

function now(): int {
  return time();
}

function client_ip(): string {
  return $_SERVER['REMOTE_ADDR'] ?? '';
}

function user_agent(): string {
  return substr($_SERVER['HTTP_USER_AGENT'] ?? '', 0, 500);
}
