import os
from PIL import Image

def resize_icon(source_path, size, output_filename):
    try:
        # Apri l'immagine sorgente
        img = Image.open(source_path)
        
        # Ridimensiona l'immagine (usando Lanczos per la massima qualità)
        img_resized = img.resize((size, size), Image.Resampling.LANCZOS)
        
        # Salva l'immagine nella cartella di destinazione
        os.makedirs(os.path.dirname(output_filename), exist_ok=True)
        img_resized.save(output_filename)
        print(f"✅ Creata icona {size}x{size}: {output_filename}")
        
    except Exception as e:
        print(f"❌ Errore durante la creazione dell'icona {size}x{size}: {e}")

# Nome del file PNG che hai creato tu
source_image = "mia_icona.png"

# Cartella di destinazione per le icone web
base_dir = os.path.join(os.path.dirname(__file__), "static", "icons")

if not os.path.exists(source_image):
    print(f"⚠️ ATTENZIONE: Non ho trovato il file '{source_image}'.")
    print(f"Assicurati di rinominare la tua icona in '{source_image}' e di metterla nella stessa cartella di questo script.")
else:
    print("Elaborazione delle icone in corso...")
    # Crea l'icona 192x192
    resize_icon(source_image, 192, os.path.join(base_dir, 'icon-192.png'))
    
    # Crea l'icona 512x512
    resize_icon(source_image, 512, os.path.join(base_dir, 'icon-512.png'))
    
    print("🎉 Operazione completata con successo!")
