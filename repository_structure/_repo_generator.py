import os
import hashlib
import zipfile
import shutil
import xml.etree.ElementTree as ET

# Configuration
REPO_ROOT = os.getcwd()
ZIPS_DIR = os.path.join(REPO_ROOT, 'zips')

# Addons to include
# Path: (Source Directory, Exclusion List)
ADDONS = {
    'script.simkl': {
        'path': os.path.dirname(REPO_ROOT), # ../ (c:\code\simkl)
        'exclude': [
            '.git', '.github', '.gitignore', '__pycache__', '*.pyc', 
            'repository_structure', '*.zip', 'create_assets.py', 
            '.idea', '.vscode'
        ]
    },
    'repository.bardolph77': {
        'path': os.path.join(REPO_ROOT, 'repository.bardolph77'),
        'exclude': ['.git', '__pycache__', '*.pyc']
    }
}

def get_addon_info(addon_xml_path):
    try:
        tree = ET.parse(addon_xml_path)
        root = tree.getroot()
        addon_id = root.get('id')
        version = root.get('version')
        return addon_id, version
    except Exception as e:
        print(f"Error parsing {addon_xml_path}: {e}")
        return None, None

def create_zip(source_dir, zip_path, exclude_patterns):
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(source_dir):
            # Filtering directories
            dirs[:] = [d for d in dirs if not any(
                pattern in d or (pattern.startswith('*') and d.endswith(pattern[1:]))
                for pattern in exclude_patterns
            )]
            
            for file in files:
                # Filtering files
                if any(
                    pattern == file or (pattern.startswith('*') and file.endswith(pattern[1:]))
                    for pattern in exclude_patterns
                ):
                    continue
                
                file_path = os.path.join(root, file)
                archive_name = os.path.relpath(file_path, os.path.dirname(source_dir)) # Include parent folder name structure usually?
                # Actually, Kodi zips verify that the top level folder matches the addon ID.
                # If source_dir is 'c:\code\simkl', relpath to 'c:\code' gives 'simkl'.
                # But the addon ID is 'script.simkl'. The folder name SHOULD match the ID.
                # 'c:\code\simkl' does NOT match 'script.simkl'. 
                # So we must manually prefix the zip entries with the addon ID.
                
                # Relpath from source root
                rel_path = os.path.relpath(file_path, source_dir)
                # Addon ID from XML
                # We can pass addon_id to this function to be safe
                
                # Wait, I need the addon ID inside this function to create the root folder correctly.
                # I'll rely on the caller to handle the path or just create the structure 'addon_id/file'.
                pass 

def create_addon_zip(addon_id, version, source_path, zips_path, exclude_patterns):
    addon_zip_dir = os.path.join(zips_path, addon_id)
    os.makedirs(addon_zip_dir, exist_ok=True)
    
    zip_filename = f"{addon_id}-{version}.zip"
    zip_full_path = os.path.join(addon_zip_dir, zip_filename)
    
    print(f"Creating ZIP for {addon_id} v{version}...")
    
    with zipfile.ZipFile(zip_full_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        # We need to walk the source_path, but write into the zip as "addon_id/..."
        for root, dirs, files in os.walk(source_path):
            # Modify dirs in-place to prune excluded directories
            # Simple mostly-exact matching for now
            dirs[:] = [d for d in dirs if d not in exclude_patterns and d != '__pycache__' and not d.startswith('.')]
            
            for file in files:
                 if file in exclude_patterns or file.endswith('.pyc') or file.startswith('.'):
                     continue
                 
                 # Check simple wildcard extensions if needed, but for now specific list
                 skip = False
                 for pattern in exclude_patterns:
                     if pattern.startswith('*') and file.endswith(pattern[1:]):
                         skip = True
                         break
                 if skip: continue

                 abs_path = os.path.join(root, file)
                 rel_path = os.path.relpath(abs_path, source_path)
                 
                 # The zip file must contain a root directory named <addon_id>
                 zip_entry_name = os.path.join(addon_id, rel_path)
                 zf.write(abs_path, zip_entry_name)
    
    # Create MD5
    with open(zip_full_path, 'rb') as f:
        md5_hash = hashlib.md5(f.read()).hexdigest()
    
    with open(zip_full_path + '.md5', 'w') as f:
        f.write(md5_hash)
        
    print(f"Created {zip_filename} and MD5.")
    
    # Copy assets if they exist (icon.png, fanart.jpg, changelog.txt)
    for asset in ['icon.png', 'fanart.jpg', 'changelog.txt']:
        src = os.path.join(source_path, asset)
        if os.path.exists(src):
            shutil.copy2(src, addon_zip_dir)
            
    return zip_full_path

def generate_addons_xml(addons, zips_path):
    print("Generating addons.xml...")
    root = ET.Element('addons')
    
    for addon_id in addons:
        # Check source addon.xml
        # But wait, we should read it from the ZIP or the source? Source is easier.
        config = ADDONS.get(addon_id)
        if not config: continue
        
        xml_path = os.path.join(config['path'], 'addon.xml')
        if not os.path.exists(xml_path):
            print(f"Skipping {addon_id}, addon.xml not found at {xml_path}")
            continue
            
        try:
            tree = ET.parse(xml_path)
            addon_root = tree.getroot()
            root.append(addon_root)
        except Exception as e:
            print(f"Failed to parse {xml_path}: {e}")
            
    # Write addons.xml
    addons_xml_path = os.path.join(zips_path, 'addons.xml')
    tree = ET.ElementTree(root)
    tree.write(addons_xml_path, encoding='UTF-8', xml_declaration=True)
    
    # MD5 for addons.xml
    with open(addons_xml_path, 'rb') as f:
        md5_hash = hashlib.md5(f.read()).hexdigest()
    
    with open(addons_xml_path + '.md5', 'w') as f:
        f.write(md5_hash)
        
    print(f"Generated addons.xml and MD5 at {zips_path}")

def main():
    if not os.path.exists(ZIPS_DIR):
        os.makedirs(ZIPS_DIR)
        
    processed_addons = []
    
    for addon_id, config in ADDONS.items():
        base_path = config['path']
        xml_path = os.path.join(base_path, 'addon.xml')
        
        if not os.path.exists(xml_path):
            print(f"ERROR: addon.xml not found for {addon_id} at {xml_path}")
            continue
            
        real_id, version = get_addon_info(xml_path)
        if real_id != addon_id:
            print(f"WARNING: Directory/Config ID {addon_id} does not match XML ID {real_id}")
            # We trust the XML ID usually, but we need to zip it as the XML ID
        
        if real_id and version:
            create_addon_zip(real_id, version, base_path, ZIPS_DIR, config['exclude'])
            processed_addons.append(real_id)
            
    generate_addons_xml(processed_addons, ZIPS_DIR)
    print("Repository build complete.")

if __name__ == '__main__':
    main()
