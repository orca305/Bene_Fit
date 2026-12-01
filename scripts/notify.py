"""A Windows notification for the signed-in user. Nothing is installed and failures never stop the caller."""
import os
import subprocess

# The two texts travel in the environment, so they are never read as PowerShell.
SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$texts = $xml.GetElementsByTagName('text')
$texts.Item(0).AppendChild($xml.CreateTextNode($env:BENE_FIT_TITLE)) | Out-Null
$texts.Item(1).AppendChild($xml.CreateTextNode($env:BENE_FIT_TEXT)) | Out-Null
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($xml))
"""


def notify(title, text):
    """True when Windows accepted the notification. Focus settings can still keep it silent."""
    if os.name != 'nt':
        return False
    try:
        done = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', SCRIPT],
                              env={**os.environ, 'BENE_FIT_TITLE':title, 'BENE_FIT_TEXT':text},
                              capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0
