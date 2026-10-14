$ErrorActionPreference = 'Stop'
$researchRoot = $PSScriptRoot
$evidenceRoot = Join-Path $researchRoot 'evidence'
New-Item -ItemType Directory -Force -Path $evidenceRoot | Out-Null
$utf8 = [Text.UTF8Encoding]::new($false)
$events = [Collections.Generic.List[object]]::new()
$candidates = [Collections.Generic.List[object]]::new()
$usedArtists = @{}
$usedRecordingHashes = @{}
$families = @('DnB','JazzSoul','Afrobeats','Pop','HipHopRnB','House','Techno','Trance','ReggaeDancehall','Rock','Latin')
function Save-Json($name,$value) { [IO.File]::WriteAllText((Join-Path $researchRoot $name),($value|ConvertTo-Json -Depth 30),$utf8) }
function Get-Metadata($url,$path) {
    $r = Invoke-WebRequest -Uri $url -TimeoutSec 30 -MaximumRedirection 5
    if ($r.RawContentLength -gt 4194304) { throw 'Metadata exceeds 4 MiB bound' }
    [IO.File]::WriteAllText($path,$r.Content,$utf8)
    return $r.Content
}
foreach ($genre in $families) {
    $searchPath = Join-Path $researchRoot ($genre+'-search-v3.json')
    if ($genre -eq 'DnB') { $searchPath = Join-Path $researchRoot 'DnB_broad-search.json' }
    $search = Get-Content -LiteralPath $searchPath -Raw | ConvertFrom-Json
    # One artist across the entire expansion, with Single releases first.
    # This is preselection by metadata and rights, never substitution for a render failure.
    $releases = @($search.response.docs | Sort-Object @{Expression={if($_.subject -contains 'Single'){0}else{1}}},identifier)
    $genreCount = 0
    $attempts = 0
    foreach ($release in $releases) {
        if ($genreCount -ge 10 -or $attempts -ge 24) { break }
        $artist = [string]$release.creator
        if (-not $artist -or $usedArtists.ContainsKey($artist.ToLowerInvariant())) { continue }
        $attempts++
        $item = [string]$release.identifier
        $metaUrl = 'https://archive.org/metadata/'+$item
        $licenseUrl = 'https://archive.org/download/'+$item+'/License.txt'
        $metaPath = Join-Path $evidenceRoot ($item+'-metadata.json')
        $licensePath = Join-Path $evidenceRoot ($item+'-License.txt')
        try {
            $meta = Get-Metadata $metaUrl $metaPath | ConvertFrom-Json
            $licenseText = Get-Metadata $licenseUrl $licensePath
            $licenses = @{}
            foreach ($line in ($licenseText -split '\r?\n')) {
                if ($line -match '^\s*(\d+)\s*\|\s*(https?://creativecommons\.org/licenses/[^\s]+)\s*$') {
                    $ordinal = [int]$Matches[1]
                    if ($licenses.ContainsKey($ordinal)) { throw 'Duplicate track license ordinal' }
                    $licenses[$ordinal] = @{url=$Matches[2];line=$line.Trim()}
                }
            }
            $selected = $null
            foreach ($file in ($meta.files|Where-Object {$_.source -eq 'original' -and $_.name -match '^\d+-.+\.mp3$'}|Sort-Object name)) {
                $ordinal = [int](($file.name -split '-')[0])
                if (-not $licenses.ContainsKey($ordinal)) { continue }
                $right = $licenses[$ordinal]
                if ($right.url -notmatch '^https?://creativecommons\.org/licenses/(by|by-sa)/(\d\.\d)(/[a-z]{2})?/?$') { continue }
                $duration = 0.0
                if (-not [double]::TryParse([string]$file.length,[Globalization.NumberStyles]::Float,[Globalization.CultureInfo]::InvariantCulture,[ref]$duration)) { continue }
                if ($duration -lt 90 -or $duration -gt 600 -or [long]$file.size -gt 41943040 -or -not $file.sha1) { continue }
                if ($usedRecordingHashes.ContainsKey([string]$file.sha1)) { continue }
                $selected = @{file=$file;ordinal=$ordinal;right=$right;duration=$duration}
                break
            }
            if (-not $selected) { throw 'No eligible 90-600 second original MP3 with unique per-track BY/BY-SA license and declared SHA1' }
            $file=$selected.file
            $download='https://archive.org/download/'+$item+'/'+[Uri]::EscapeDataString([string]$file.name)
            $head = @{status='not_checked'}
            try {
                $h=Invoke-WebRequest -Uri $download -Method Head -TimeoutSec 20 -MaximumRedirection 5
                $head=@{status=[int]$h.StatusCode;content_type=[string]$h.Headers['Content-Type'];content_length=[string]$h.Headers['Content-Length'];checked_utc=[DateTime]::UtcNow.ToString('o');body_downloaded=$false}
            } catch { $head=@{status='request_failed';error=$_.Exception.Message;checked_utc=[DateTime]::UtcNow.ToString('o');body_downloaded=$false} }
            $trackTitle = [string]$file.title
            if (-not $trackTitle) { $trackTitle=[string]$file.name }
            $genreCount++
            $split = if($genreCount -le 8){'development'}else{'holdout'}
            $row = [ordered]@{
                id=$item+'-track-'+('{0:D2}' -f $selected.ordinal)
                recording_family_id='archive-original-sha1:'+([string]$file.sha1)
                title=$trackTitle;artist=$artist;assigned_genre=$genre;split_proposal=$split
                genre_evidence=@{status='publisher_release_metadata_mirror';tags=$meta.metadata.subject;scope=if($meta.metadata.subject -contains 'Single'){'single release'}else{'album release; per-track genre not independently established'};source_url=$metaUrl;acoustic_verified=$false}
                filename=$file.name;direct_download_url=$download
                source_page_url='https://www.jamendo.com/album/'+($item -replace '^jamendo-','')
                archive_page_url='https://archive.org/details/'+$item;metadata_url=$metaUrl
                license_url=$selected.right.url
                track_license_evidence=@{url=$licenseUrl;ordinal=$selected.ordinal;line=$selected.right.line;scope='per-track ordinal, never album override';sha256=(Get-FileHash -LiteralPath $licensePath -Algorithm SHA256).Hash.ToLowerInvariant()}
                duration_seconds=$selected.duration;duration_evidence='Archive original-file declaration; ffprobe not performed'
                expected_bytes=[long]$file.size
                published_source_hash=@{algorithm='SHA1';value=$file.sha1;status='publisher mirror declaration, actual media unacquired'}
                source_evidence_snapshot=@{metadata_path=$metaPath;metadata_sha256=(Get-FileHash -LiteralPath $metaPath -Algorithm SHA256).Hash.ToLowerInvariant();license_path=$licensePath}
                download_head_check=$head
                vocals_status=if($meta.metadata.subject -contains 'vocals'){'release_declared_unverified'}elseif($meta.metadata.subject -contains 'instrumental'){'release_declared_instrumental'}else{'unknown_not_inferred'}
                attribution=$trackTitle+' by '+$artist+'; https://www.jamendo.com/album/'+($item -replace '^jamendo-','')+'; '+$selected.right.url+'; any DJAI adaptation must be credited as changed'
                eligibility_status='research_candidate_not_frozen_or_audio_qualified'
                remaining_checks=@('actual media SHA256 and declared SHA1','full duration decode','same recording family across different masters/encodes','actual vocals and first vocal bar','per-track acoustic genre for albums','source rights scope and attribution closure','blind rendered audio qualification')
            }
            $candidates.Add($row)
            $usedArtists[$artist.ToLowerInvariant()]=$true
            $usedRecordingHashes[[string]$file.sha1]=$true
            $events.Add(@{genre=$genre;item=$item;status='research_candidate';id=$row.id;head_status=$head.status})
            Write-Output ('CANDIDATE '+$genre+' '+$row.id+' '+$artist+' '+$head.status)
        } catch {
            $events.Add(@{genre=$genre;item=$item;status='research_excluded_or_fetch_failed';error=$_.Exception.Message})
            Write-Output ('EXCLUDED '+$genre+' '+$item+' '+$_.Exception.Message)
        }
        Save-Json 'archive-track-candidates.json' @{schema_version=1;created_utc=[DateTime]::UtcNow.ToString('o');media_downloaded=$false;cohort_frozen=$false;tracks=$candidates.ToArray();events=$events.ToArray();target_per_genre=10;global_artist_unique=$true;original30_unchanged=$true}
    }
    Write-Output ('GENRE '+$genre+' candidates='+$genreCount+' attempts='+$attempts)
}
Save-Json 'archive-track-candidates.json' @{schema_version=1;created_utc=[DateTime]::UtcNow.ToString('o');media_downloaded=$false;cohort_frozen=$false;tracks=$candidates.ToArray();events=$events.ToArray();target_per_genre=10;global_artist_unique=$true;original30_unchanged=$true}
