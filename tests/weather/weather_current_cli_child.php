<?php
declare(strict_types=1);
parse_str($argv[1], $_GET);
$_SERVER['REQUEST_METHOD'] = 'GET';
$_SERVER['DOCUMENT_ROOT'] = '';
require dirname(__DIR__) . '/public/viewer/weather/current.php';
