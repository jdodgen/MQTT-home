# MIT Licence copyright 2026 Jim dodgen
# install Mosquitto #this had some breakage 
TESTING=True
# cut and paste these a few at a time
def install_script():
'''
sudo apt-add-repository ppa:mosquitto-dev/mosquitto-ppa
sudo apt-get update
sudo apt update
sudo apt install --reinstall ca-certificates
sudo update-ca-certificates
sudo apt-add-repository ppa:mosquitto-dev/mosquitto-ppa
sudo rm /etc/apt/sources.list.d/shiftkey-packages.list
sudo apt clean
sudo apt update
sudo apt install -y mosquitto mosquitto-clients
systemctl status mosquitto.service
'''

