$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process py -ArgumentList "manage.py","runserver","127.0.0.1:8000" -WorkingDirectory (Join-Path $root "cabinet")
Start-Process py -ArgumentList "manage.py","runserver","127.0.0.1:8001" -WorkingDirectory (Join-Path $root "tickets")
Start-Process py -ArgumentList "manage.py","runserver","127.0.0.1:8002" -WorkingDirectory (Join-Path $root "billing")
Write-Output "Кабинет: http://127.0.0.1:8000  Журнал: http://127.0.0.1:8001  Расчет: http://127.0.0.1:8002"
