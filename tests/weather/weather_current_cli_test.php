<?php
/** Exercise the public route in separate CLI processes, with no server. */
declare(strict_types=1);

$dir = sys_get_temp_dir() . '/tasia-weather-current-' . bin2hex(random_bytes(8));
if (!mkdir($dir, 0700, true)) {
    throw new RuntimeException('Cannot create synthetic data directory');
}
putenv('TASIA_WEATHER_DATA_DIR=' . $dir);
putenv('TASIA_WEATHER_STORE=' . dirname(__DIR__) . '/private/weather/store.php');
require dirname(__DIR__) . '/private/weather/store.php';

try {
    $docs = tasia_weather_load_all();
    $docs['profiles']['profiles']['clear']['water'] = ['state' => 0.4, 'style' => 'Ocean'];
    tasia_weather_save_document('profiles', $docs['profiles']);
    $request = static function (string $query): array {
        $process = proc_open(
            [PHP_BINARY, __DIR__ . '/weather_current_cli_child.php', $query],
            [0 => ['pipe', 'r'], 1 => ['pipe', 'w'], 2 => ['pipe', 'w']],
            $pipes
        );
        if (!is_resource($process)) {
            throw new RuntimeException('Cannot start CLI fixture');
        }
        fclose($pipes[0]);
        $body = stream_get_contents($pipes[1]);
        $errors = stream_get_contents($pipes[2]);
        fclose($pipes[1]);
        fclose($pipes[2]);
        if (proc_close($process) !== 0 || $errors !== '') {
            throw new RuntimeException('CLI fixture failed: ' . $errors);
        }
        return json_decode($body, true, 512, JSON_THROW_ON_ERROR);
    };
    foreach (['grid=fixture', 'grid=fixture&water=0', 'grid=fixture&water=true', 'grid=fixture&water[]=1'] as $query) {
        if (array_key_exists('water', $request($query))) {
            throw new RuntimeException('Non-opt-in client received water');
        }
    }
    $extended = $request('grid=fixture&water=1');
    if (($extended['water'] ?? null) !== ['state' => 0.4, 'style' => 'Ocean']) {
        throw new RuntimeException('Opt-in client did not receive water');
    }
    unset($docs['profiles']['profiles']['clear']['water']);
    tasia_weather_save_document('profiles', $docs['profiles']);
    if (array_key_exists('water', $request('grid=fixture&water=1'))) {
        throw new RuntimeException('Missing water was emitted');
    }
    echo "Weather current: 6 CLI checks passed\n";
} finally {
    foreach (glob($dir . '/*') ?: [] as $file) {
        @unlink($file);
    }
    @unlink($dir . '/.lock');
    @rmdir($dir);
}
