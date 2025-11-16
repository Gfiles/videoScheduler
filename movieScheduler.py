"""
pyinstaller --onefile videoDay.py
"""
import mimetypes
import subprocess
import time
import json
import os
import sys
import requests #pip install requests
import platform
from datetime import datetime, timedelta
import shutil
import signal
import serial.tools.list_ports
import random
from urllib.parse import urlparse
from inputimeout import inputimeout, TimeoutOccurred #pip install inputimeout
from PIL import Image #pip install pillow
import threading
import ctypes
from pynput.keyboard import Key, Controller

keyboard = Controller()

#----- Configuration Variables -----
VERSION = "2025.11.16"
print(f"Version : {VERSION}")
OS = platform.system()
machine_arch = platform.machine().lower()
if OS == "Linux":
    if machine_arch in ('aarch64', 'arm64'):
        OS = "Rasp-Pi"
print(f"OS: {OS}")

if OS == "Windows":
	from pystray import MenuItem as item, Icon as icon #pip install pystray

#---------- Reusable Functions ----------
def download_file_with_progress(url, destination_path):
    """Downloads a file from a URL to a destination, showing a progress bar."""
    try:
        response = requests.get(url, stream=True)
        response.raise_for_status()  # Raise an exception for bad status codes
        total_size = int(response.headers.get('content-length', 0))
        
        with open(destination_path, 'wb') as f:
            downloaded_size = 0
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
                downloaded_size += len(chunk)
                done = int(50 * downloaded_size / total_size) if total_size > 0 else 0
                sys.stdout.write(f'\r[{"#" * done}{"-" * (50 - done)}] {downloaded_size / 1048576:.2f} MB / {total_size / 1048576:.2f} MB')
                sys.stdout.flush()
        print(f"\nDownloaded {os.path.basename(destination_path)} successfully.")
        return True
    except requests.exceptions.RequestException as e:
        print(f"\nError downloading {url}: {e}")
        return False

#---------- Functions --------------
def download_and_replace(download_url):
	global OS
	exe_path = sys.argv[0]
	tmp_path = exe_path + ".new"
	print(f"Downloading update from {download_url} ...")
	if not download_file_with_progress(download_url, tmp_path):
		print("Update failed. Could not download the new version.")
		return
	# Create a batch file to replace the running exe after exit
	if OS == "Windows":
		bat_path = exe_path + ".bat"
		with open(bat_path, "w") as bat:
			bat.write(f"""@echo off
ping 127.0.0.1 -n 3 > nul
move /Y "{tmp_path}" "{exe_path}"
start "" "{exe_path}"
del "%~f0"
""")
		print("Restarting with update...")
		os.startfile(bat_path)

	else:
		bat_path = exe_path + ".sh"
		with open(bat_path, "w") as bat:
			bat.write(f"""#!/bin/bash
sleep 3
mv -f "{tmp_path}" "{exe_path}"
"./{exe_path}"
""")
		os.chmod(tmp_path, 0o755)
		print("Restarting with update...")
		os.system(f"sh {bat_path}")

	sys.exit(0)

def check_update(fileURL):
	getFileDate = get_modified_date(fileURL)
	if "An error occurred" in getFileDate or "No Last-Modified header found." in getFileDate:
		print(getFileDate)
		return

	newVersionDT = datetime.strptime(getFileDate, "%a, %d %b %Y %H:%M:%S %Z")
	versionDt = datetime.strptime(VERSION, "%Y.%m.%d")
	print(f"Current Version Date: {versionDt}")
	print(f"New Version Date: {newVersionDT}")
	if versionDt.date() < newVersionDT.date():
		print("Update available!")
		print(f"Download link: {fileURL}")
		download_and_replace(NEW_APP)
	else:
		print("You are using the latest version.")
		
def readConfig(settingsFile):
	if os.path.isfile(settingsFile):
		with open(settingsFile) as json_file:
			data = json.load(json_file)
	else:
		#Teste if mpv Exists
		installApps()
		#Download respective config_editor files
		print("Downloading config editor...")
		if OS == "Windows":
			editor_url = "http://proj.ydreams.global/ydreams/apps/ydPlayer/config_editor.exe"
			editor_exe_path = os.path.join(cwd, "config_editor.exe")
			download_file_with_progress(editor_url, editor_exe_path)
		elif OS == "Rasp-Pi":
			editor_url = "http://proj.ydreams.global/ydreams/apps/ydPlayer/config_editor_arm64"
			editor_exe_path = os.path.join(cwd, "config_editor")
			download_file_with_progress(editor_url, editor_exe_path)
			subprocess.run(["chmod", "+x", "config_editor"])
		else:
			editor_url = "http://proj.ydreams.global/ydreams/apps/ydPlayer/config_editor_deb"
			editor_exe_path = os.path.join(cwd, "config_editor")
			download_file_with_progress(editor_url, editor_exe_path)
			subprocess.run(["chmod", "+x", "config_editor"])
		
		try:
			videoPlaying = subprocess.run(["mpv"], stdout = subprocess.DEVNULL) #do not show output
		except FileNotFoundError:
			try:
				user_input = inputimeout(prompt="mpv not installed, Please install manually, exiting...", timeout=60)
			except TimeoutOccurred:
				print('Time is up! Continuing with the script...')
			sys.exit(0)

		# --- Architecture-specific modifications ---
		if OS == "Windows":
			updateApp = "https://proj.ydreams.global/ydreams/apps/ydPlayer/movieScheduler.exe"
		elif OS == "Rasp-Pi":
			updateApp = "https://proj.ydreams.global/ydreams/apps/ydPlayer/movieScheduler_arm64"

		else:
			updateApp = "https://proj.ydreams.global/ydreams/apps/ydPlayer/movieScheduler_deb"

		data = {
				"updateApp" : updateApp,
				"medias": [
					{
						"date" : "2025.11.16",
						"time" : "09:00",	
						"mediaPlayer": "mpv.exe -fs --volume=100 --osc=no --title=mpvPlay",
						"audioOut" : "auto",
						"fileUrl": "https://proj.ydreams.global/ydreams/videos/no_app.mp4",
						"lastModified": ""
					}
				]
			}
			
		# Serializing json
		json_object = json.dumps(data, indent=4)
 
		# Writing to config.json
		with open(settingsFile, "w") as outfile:
			outfile.write(json_object)
		print(f"Config file {settingsFile} created with default values.")
		try:
			getInput = inputimeout(prompt="Do you want to edit the config file? (y/n): ", timeout=60)
			print(f'You entered: {getInput}')
		except TimeoutOccurred:
			print('Time is up! Continuing with the script...')
			getInput = ""
		if getInput.lower() == "y":
			open_config_file()
			print("After editing, please restart the script.")
			sys.exit(0)
	return data

def killProcess(processName):
	# Extract just the executable name if a path is provided
	process_base_name = os.path.basename(processName)
	if OS == "Windows":
		# Add .exe if not present for Windows taskkill
		if not process_base_name.lower().endswith('.exe'):
			process_base_name += '.exe'
		subprocess.run(["taskkill", "/IM", process_base_name, "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
	elif OS == "Rasp-Pi":
		if process_base_name == "cvlc":
			subprocess.run(["pkill", "vlc"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
		else:
			subprocess.run(["pkill", process_base_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
	else:
		subprocess.run(["pkill", process_base_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def installApps():
	try:
		#install mpv
		if OS == "Windows":
			if not shutil.which("mpv"):
				print("Installing mpv")
				subprocess.run(["winget", "install", "mpv", "--accept-package-agreements", "--accept-source-agreements"])
			if not shutil.which("ffmpeg"):
				print("Installing ffmpeg")
				subprocess.run(["winget", "install", "ffmpeg", "--accept-package-agreements", "--accept-source-agreements"])
		else:
			if not shutil.which("mpv"):
				subprocess.run(["sudo", "apt", "install", "mpv", "-y"])
			if not shutil.which("feh"):
				subprocess.run(["sudo", "apt", "install", "feh", "-y"])
		return True
	except:
		print(f"problemas installing apps please install manually, exiting...")
		return False

def get_modified_date(url):
	try:
		response = requests.head(url)  # Use HEAD request to get headers
		if 'Last-Modified' in response.headers:
			return response.headers['Last-Modified']
		else:
			return "No Last-Modified header found."
	except requests.exceptions.RequestException as e:
		return f"An error occurred: {e}"
	 
def saveConfigFile(configFile, config):
	# Serialize the config to a file
	jsonObject = json.dumps(config, indent=4)
	with open(configFile, 'w', encoding='utf-8') as f:
		f.write(jsonObject)
	print(f"Config saved to {configFile}")
	
def downloadContents():
	# Read Download.json
	#config = readConfig(settingsFile)
	medias = config.get("medias", [])

	for media in medias:
		downLoadFile = False
		mediaurl = media.get("fileUrl", "")
		mediaLastModified = media.get("lastModified", "")
		mediaDate = get_modified_date(mediaurl)
		#check if media is newer than lastModified
		#get file name from media URL
		fileName = os.path.basename(mediaurl)
		#print(f"File Name: {fileName}")
		filePath = os.path.join(mediaFolder, fileName)
		localMedias.append(filePath)
		print(f"File Path: {filePath}")
		if not os.path.isfile(filePath):
			downLoadFile = True
		if mediaDate != "No Last-Modified header found." and mediaDate != mediaLastModified:
			downLoadFile = True
		if downLoadFile:
			if download_file_with_progress(mediaurl, filePath):
				media["lastModified"] = mediaDate
				saveConfigFile(settingsFile, config)
		else:
			print(f"Media up to date")

	print("Finished Downloading")

def check_file_type(file_path):
	# Guess the MIME type
	mime_type, _ = mimetypes.guess_type(file_path)
	#print(f"mime_type {mime_type} of {file_path}")
	if mime_type:
		if mime_type.startswith('audio'):
			return "audioFile"
		elif mime_type.startswith('video'):
			return "videoFile"
		else:
			return "This file is neither audio nor video."
	else:
		return "Could not determine the file type."

def check_internet(url):
	try:
		# how to get main url domain
		parsed_url = urlparse(url)
		# parsed_url is now:
		# ParseResult(scheme='https', netloc='proj.ydreams.global', path='/firjan/e7-habilidades/totem-01/idle.mp4', params='', query='', fragment='')
		base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
		#print(f"check_internet: {base_url}")
		
		response = requests.get(base_url, timeout=5)
		return True if response.status_code == 200 else False
	except requests.ConnectionError:
		return False

def signal_handler(sig, frame):
	if sig == 15:
		print('Received Close signal')
	else:
		print('Received signal:', sig)
	global running
	
	# Kill all potential media player processes
	killProcess("mpv")
	if OS == "Windows":
		if tray_icon and tray_icon.visible:
			tray_icon.stop()
	running = False
	sys.exit(0)
    
def find_all(a_str, sub):
    start = 0
    while True:
        start = a_str.find(sub, start)
        if start == -1: 
            return
        yield start
        start += len(sub) # use start += 1 to find overlapping matches

def find_audio_devices(audioOut):
	if OS == "Windows":
		audio_list = subprocess.check_output(["mpv", "--audio-device=help"]).decode("utf-8")
		device = ""
		device_list = []
		for i in audio_list:
			device += i
			if i == "\n":
				device_list.append(device)
				device = ""
		
		for new in device_list:
			if audioOut in new:
				get_device = list(find_all(new, "'"))
				return f"--audio-device={new[get_device[0]+1:get_device[1]]}"
		
	else:
		audio_list = subprocess.Popen(["aplay", "-l"], stdout=subprocess.PIPE)

def hide_console():
	"""Hides the console window on Windows."""
	if OS == "Windows":
		try:
			whnd = ctypes.windll.kernel32.GetConsoleWindow()
			if whnd != 0:
				ctypes.windll.user32.ShowWindow(whnd, 0) # 0 = SW_HIDE
		except Exception as e:
			print(f"Error hiding console: {e}")

def open_config_file():
	"""Launches the config_editor.py GUI application."""
	if OS == "Windows":
		editor_exe_path = os.path.join(cwd, "config_editor.exe")
	else:
		editor_exe_path = os.path.join(cwd, "config_editor")
	
	print("Attempting to open config editor...")
	try:
		if os.path.exists(editor_exe_path):
			print(f"Launching editor executable: {editor_exe_path} with file {settingsFile}")
			subprocess.Popen([editor_exe_path, settingsFile])
		else:
			print(f"Error: Could not find '{editor_exe_path}' in {cwd}")
	except Exception as e:
		print(f"Error opening config file: {e}")
		if OS == "Windows":
			print("Opening config file in Notepad++")
			programFiles = os.getenv("ProgramFiles", "C:\\Program Files")
			notePadProgram = os.path.join(programFiles, "Notepad++", "notepad++.exe")
			subprocess.Popen([notePadProgram, settingsFile])
		else:
			subprocess.Popen(["geany", settingsFile])

def on_exit(icon, item):
	print("Exiting from tray icon...")
	if OS == "Windows":
		icon.stop()
	signal_handler(signal.SIGINT, None)

def setup_tray_icon(icon_path):
	title = f"ydPlayer v{VERSION}"
	image = Image.open(icon_path)
	menu = (
		item(f"Version: {VERSION}", None, enabled=False),
		item('Edit Settings', open_config_file), 
		item('Exit', on_exit),
	)
	tray_icon = icon("ydPlayer", image, title, menu)
	tray_icon.run()

#---------- End Functions --------------
# Register the signal handler
signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)  # Optional: Handle Ctrl+C

# Get the current working
# directory (CWD)

try:
	this_file = __file__
except NameError:
	this_file = sys.argv[0]
this_file = os.path.abspath(this_file)
if getattr(sys, 'frozen', False):
	cwd = os.path.dirname(sys.executable)
	bundle_dir = sys._MEIPASS
else:
	cwd = os.path.dirname(this_file)
	bundle_dir = os.path.dirname(os.path.abspath(__file__))

print("Current working directory:", cwd)
if OS == "Windows":
	killProcess("mpv.exe")
else:
	killProcess("mpv")

if OS == "Windows":
	# --- Setup System Tray Icon ---
	tray_icon = None
	icon_path = os.path.join(bundle_dir, 'icon.png')
	if os.path.exists(icon_path):
		print("Starting system tray icon...")
		tray_thread = threading.Thread(target=setup_tray_icon, args=(icon_path,), daemon=True)
		tray_thread.start()
		# A small delay to allow the icon to initialize, especially on slower systems
		time.sleep(1)
	else:
		print(f"Warning: Icon file not found at '{icon_path}'. System tray icon will not be displayed.")
		print("Please create an 'icon.png' file in the application directory.")


#check for folders and create if necessary
mediaFolder = os.path.join(cwd, "contents")
if not os.path.exists(mediaFolder):
	os.mkdir( mediaFolder)
localMedias = list()
# Config File Download
myName = os.path.splitext(os.path.basename(sys.argv[0]))[0]
#print(f"Script name: {myName}")
settingsFile = os.path.join(cwd, f"{myName}.json")
config = readConfig(settingsFile)
uart = config.get("uart", "auto")
baudrate = int(config.get("baudrate", 9600))
useSerial = bool(config.get("useSerial", False))
usbName = config.get("usbName", "CH340")
arduinoDriver = config.get("arduinoDriver", "USB\\VID_1A86&PID_7523")
if OS == "Linux":
	NEW_APP = config.get("updateApp", "https://proj.ydreams.global/ydreams/apps/ydPlayer/movieScheduler_deb")
elif OS == "Windows":
	NEW_APP = config.get("updateApp", "https://proj.ydreams.global/ydreams/apps/ydPlayer/movieScheduler.exe")
else:
	NEW_APP = config.get("updateApp", "https://proj.ydreams.global/ydreams/apps/ydPlayer/movieScheduler_arm64")

medias = config.get("medias", [])

if check_internet(NEW_APP):
	check_update(NEW_APP)
	downloadContents()
else:
	for media in medias:
		mediaurl = media.get("fileUrl", "")
		fileName = os.path.basename(mediaurl)
		filePath = os.path.join(mediaFolder, fileName)
		localMedias.append(filePath)

#check number of files
if len(localMedias) == 0:
	try:
		user_input = inputimeout(prompt='No media files found, exiting...', timeout=60)
		print(f'You entered: {user_input}')
	except TimeoutOccurred:
		print('Time is up! Continuing with the script...')
	sys.exit(0)

#Check if File Exists and remove item if none exists
localMediasCopy = localMedias.copy()
localMedias = list()
for filePath in localMediasCopy:
	if os.path.isfile(filePath):
		localMedias.append(filePath)

running = True
print("Ready")
try:
	while running:
		getDate = datetime.now().strftime("%Y.%m.%d")
		getTime = datetime.now().strftime("%H:%M")
		for media in medias:
			mediaDate = media.get("date", "")
			# mediaTime as datetime object
			mediaTime = media.get("time", "")
			# check if time is within 15min of current time
			maxTime = (datetime.strptime(mediaTime, "%H:%M") + timedelta(minutes=15)).strftime("%H:%M")
			if mediaDate == getDate and mediaTime <= getTime <= maxTime:
				fileUrl = media.get("fileUrl", "")
				fileName = os.path.basename(fileUrl)
				filePath = os.path.join(mediaFolder, fileName)
				if os.path.isfile(filePath):
					print(f"Playing media for {mediaDate} at {mediaTime}: {filePath}")
					playerCmd = media.get("mediaPlayer", "mpv").split()
					if media.get("audioOut", "auto") != "auto":
						playerCmd.append(find_audio_devices(media.get("audioOut", "auto")))
					playerCmd.append(filePath)
					killProcess(playerCmd[0])
					hide_console()
					player = subprocess.run(playerCmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
					# When Finished playing movie Send 5 keyboard presses
					for _ in range(5):
						keyboard.press("1")
						keyboard.release("1")
						time.sleep(0.5)
					print("Media playback finished. Exiting...")
					sys.exit(0)
		print("No scheduled media to play at this time. Checking again in 30 seconds...")
		time.sleep(30)
										
			
except KeyboardInterrupt:
	print("\nExiting on user request.")
	if OS == "Windows":
		if tray_icon and tray_icon.visible:
			tray_icon.stop()
	# Kill all potential media player processes
	killProcess("mpv")
	sys.exit(0)