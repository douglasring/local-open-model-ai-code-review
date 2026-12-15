<?php
// B1: split PHP files into tokens. Reads file names from stdin, one per line,
// and prints one JSON line per file: {"file": F, "tokens": [[TYPE, TEXT, LINE], ...]}.
// Run as: php -d short_open_tag=1 read-php.php < list-of-files
// This file only reads text and splits it. It holds no include, require, eval,
// or any call that would run the text it reads.

while (($line = fgets(STDIN)) !== false) {
    $file = trim($line);
    if ($file === '') {
        continue;
    }
    $text = @file_get_contents($file);
    if ($text === false) {
        echo json_encode(array("file" => $file, "error" => "cannot read file")), "\n";
        continue;
    }
    $raw = token_get_all($text); // no flags
    $tokens = array();
    $cur = 1; // running line, so one-character tokens get a line too
    foreach ($raw as $tok) {
        if (is_array($tok)) {
            // [id, text, line] -> [TYPE, TEXT, LINE]
            $tokens[] = array(token_name($tok[0]), $tok[1], $tok[2]);
            $cur += substr_count($tok[1], "\n");
        } else {
            // one-character token: the character itself is the TYPE
            $tokens[] = array($tok, $tok, $cur);
            $cur += substr_count($tok, "\n");
        }
    }
    // JSON_INVALID_UTF8_SUBSTITUTE: a file saved in an older character set still gets its line.
    echo json_encode(array("file" => $file, "tokens" => $tokens), JSON_INVALID_UTF8_SUBSTITUTE), "\n";
}
