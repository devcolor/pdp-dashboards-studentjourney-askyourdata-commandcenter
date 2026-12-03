# Run manually: the credential is entered at a masked prompt, never passed as an argument.
$path = Join-Path (Split-Path $PSScriptRoot -Parent) ".env.development.local"
$secureKey = Read-Host "Anthropic API key (hidden)" -AsSecureString
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
try {
    $env:ANTHROPIC_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    if ([string]::IsNullOrWhiteSpace($env:ANTHROPIC_API_KEY) -or $env:ANTHROPIC_API_KEY -match "\s") {
        throw "Enter a non-empty API key without whitespace."
    }
    $content = ""
    if (Test-Path -LiteralPath $path) {
        $content = [IO.File]::ReadAllText($path)
    }
    $entry = "ANTHROPIC_API_KEY=" + $env:ANTHROPIC_API_KEY
    if ($content -match "(?m)^\s*(?:export\s+)?ANTHROPIC_API_KEY\s*=") {
        $content = [regex]::Replace(
            $content,
            "(?m)^\s*(?:export\s+)?ANTHROPIC_API_KEY\s*=[^\r\n]*",
            [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $entry }
        )
    } else {
        $content = $content.TrimEnd("`r", "`n") + "`r`n" + $entry + "`r`n"
    }
    [IO.File]::WriteAllText($path, $content, (New-Object Text.UTF8Encoding($false)))
    Write-Host "Saved to the git-ignored server configuration. Restart the API to load it."
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    $secureKey.Dispose()
    $env:ANTHROPIC_API_KEY = $null
    $entry = $null
    $content = $null
}
