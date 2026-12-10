"""
Integration tests for jupyter-myst-build-proxy with JupyterHub

These tests spin up a local JupyterHub instance and verify that:
1. MyST sites build correctly
2. Assets load from the correct paths (with /user/{username}/ prefix)
3. Navigation links are rewritten correctly
4. Edge cases like username "myst-build" work correctly
"""

import re
import shutil
import time

import requests

from hub import JUPYTERHUB_URL, copy_test_site, login_and_get_cookie, spawn_server


def setup_test_site(site_root):
    """Copy the test site to the directory the proxy serves"""
    user_test_site = copy_test_site(site_root / "test-myst-site")
    print(f"Copied test site to: {user_test_site}")
    return user_test_site


def test_basic_myst_build(jupyterhub, site_root):
    """Test that a MyST site builds and loads correctly for a regular user"""
    username = "testuser"
    
    # Login and spawn server
    session = login_and_get_cookie(username)
    spawn_server(session, username)
    
    # Setup test site
    test_site = setup_test_site(site_root)
    
    # Access the MyST proxy endpoint
    myst_url = f"{JUPYTERHUB_URL}/user/{username}/myst-build/test-myst-site/"
    print(f"Accessing: {myst_url}")
    
    response = session.get(myst_url, timeout=60)
    
    # Should get building page first, then the actual site
    if response.status_code != 200:
        print(f"Error {response.status_code}: {response.text[:500]}")
    assert response.status_code == 200
    
    # Wait for build to complete (check for actual site content)
    max_wait = 60
    for i in range(max_wait):
        response = session.get(myst_url, timeout=10)
        if "Test MyST Site" in response.text and "building" not in response.text.lower():
            break
        time.sleep(2)
    
    # Verify the site loaded
    assert response.status_code == 200
    assert "Test MyST Site" in response.text
    
    # Print asset path info for debugging
    html = response.text
    if f"/user/{username}/myst-build/" in html:
        print("✓ Asset paths are correctly prefixed with user/username/myst-build/")
    elif 'href="/build/' in html:
        print("⚠ Asset paths are NOT prefixed (using /build/ directly)")
    
    # Clean up
    if test_site.exists():
        shutil.rmtree(test_site)


def test_username_myst(jupyterhub, site_root):
    """Test that username 'myst-build' works correctly (edge case)"""
    username = "myst-build"
    
    # Login and spawn server
    session = login_and_get_cookie(username)
    spawn_server(session, username)
    
    # Setup test site
    test_site = setup_test_site(site_root)
    
    # Access the MyST proxy endpoint
    # URL should be /user/myst-build/myst-build/test-myst-site/
    myst_url = f"{JUPYTERHUB_URL}/user/{username}/myst-build/test-myst-site/"
    print(f"Accessing: {myst_url}")
    
    response = session.get(myst_url, timeout=60)
    
    # Wait for build to complete
    max_wait = 60
    for i in range(max_wait):
        response = session.get(myst_url, timeout=10)
        if "Test MyST Site" in response.text and "building" not in response.text.lower():
            break
        time.sleep(2)
    
    # Verify the site loaded
    assert response.status_code == 200
    assert "Test MyST Site" in response.text
    
    # Verify assets paths are correct (should not confuse the two "myst"s)
    html = response.text
    assert f"/user/{username}/myst-build/" in html or f'href="build/' in html
    
    # Clean up
    if test_site.exists():
        shutil.rmtree(test_site)


def test_asset_loading(jupyterhub, site_root):
    """Test that JS/CSS assets load correctly with proper paths"""
    username = "alice"
    
    # Login and spawn server
    session = login_and_get_cookie(username)
    spawn_server(session, username)
    
    # Setup test site
    test_site = setup_test_site(site_root)
    
    # Access the MyST site
    myst_url = f"{JUPYTERHUB_URL}/user/{username}/myst-build/test-myst-site/"
    
    # Wait for build
    max_wait = 60
    response = None
    for i in range(max_wait):
        response = session.get(myst_url, timeout=10)
        if "Test MyST Site" in response.text and "building" not in response.text.lower():
            break
        time.sleep(2)
    
    assert response is not None, "Failed to get response from server"
    assert response.status_code == 200
    html = response.text
    
    # Extract asset URLs from HTML (look for JS and CSS files)
    
    # Find script tags
    scripts = re.findall(r'<script[^>]*src="([^"]+)"', html)
    styles = re.findall(r'<link[^>]*href="([^"]+\.css)"', html)
    
    all_assets = scripts + styles
    
    # Test loading a few assets (if any exist)
    for asset_url in all_assets[:3]:  # Test first 3 assets
        if asset_url.startswith("http"):
            # External asset, skip
            continue
        
        # Construct full URL
        if not asset_url.startswith("/"):
            full_asset_url = f"{myst_url.rstrip('/')}/{asset_url}"
        else:
            full_asset_url = f"{JUPYTERHUB_URL}{asset_url}"
        
        print(f"Testing asset: {full_asset_url}")
        asset_response = session.get(full_asset_url, timeout=10)
        
        # Should not be 404
        assert asset_response.status_code in [200, 304], \
            f"Asset failed to load: {asset_url} (status: {asset_response.status_code})"
    
    # Clean up
    if test_site.exists():
        shutil.rmtree(test_site)


def test_deep_subdirectory_paths(jupyterhub, site_root):
    """Test that MyST sites in deep subdirectories work correctly"""
    username = "bob"
    
    # Login and spawn server
    session = login_and_get_cookie(username)
    spawn_server(session, username)
    
    # Setup test site in a deep subdirectory: courses/fall/stat159
    deep_path = copy_test_site(site_root / "courses" / "fall" / "stat159")
    print(f"Copied test site to: {deep_path}")
    print(f"myst.yml exists: {(deep_path / 'myst.yml').exists()}")
    
    # Access the MyST proxy endpoint with deep path
    myst_url = f"{JUPYTERHUB_URL}/user/{username}/myst-build/courses/fall/stat159/"
    print(f"Accessing: {myst_url}")
    
    response = session.get(myst_url, timeout=60)
    
    # Wait for build to complete
    max_wait = 60
    for i in range(max_wait):
        response = session.get(myst_url, timeout=10)
        if "Test MyST Site" in response.text and "building" not in response.text.lower():
            break
        time.sleep(2)
    
    # Verify the site loaded
    assert response.status_code == 200
    assert "Test MyST Site" in response.text
    
    # Verify assets paths include the deep path
    html = response.text
    assert f"/user/{username}/myst-build/courses/fall/stat159/" in html or f'href="build/' in html
    
    # Clean up - remove the entire courses directory
    courses_dir = site_root / "courses"
    if courses_dir.exists():
        shutil.rmtree(courses_dir)


def test_multiple_deep_paths(jupyterhub, site_root):
    """Test accessing multiple MyST sites at different deep paths for the same user"""
    username = "alice"  # Reuse alice from test_asset_loading
    
    # Login (server should already be spawned from previous test)
    session = login_and_get_cookie(username)
    spawn_server(session, username)
    
    # Setup two different test sites in different deep paths
    courses_dir = site_root / "courses"
    if courses_dir.exists():
        shutil.rmtree(courses_dir)

    # First site: courses/fall/stat159
    fall_path = copy_test_site(courses_dir / "fall" / "stat159")

    # Second site: courses/spring/stat159
    spring_path = copy_test_site(courses_dir / "spring" / "stat159")
    
    # Modify spring site to distinguish it
    spring_index = spring_path / "index.md"
    if spring_index.exists():
        content = spring_index.read_text()
        content = content.replace("Test MyST Site", "Spring Semester MyST Site")
        spring_index.write_text(content)
    
    print(f"Created fall site at: {fall_path}")
    print(f"Created spring site at: {spring_path}")
    
    # Test fall site
    fall_url = f"{JUPYTERHUB_URL}/user/{username}/myst-build/courses/fall/stat159/"
    print(f"Accessing fall site: {fall_url}")
    
    max_wait = 60
    fall_response = None
    for i in range(max_wait):
        try:
            fall_response = session.get(fall_url, timeout=30)
            if fall_response.status_code == 200 and "building" not in fall_response.text.lower():
                break
        except requests.exceptions.Timeout:
            print(f"Timeout on attempt {i+1}, retrying...")
            continue
        except requests.exceptions.RequestException as e:
            print(f"Request exception on attempt {i+1}: {e}")
            continue
        time.sleep(2)
    
    assert fall_response is not None
    assert fall_response.status_code == 200, f"Got status {fall_response.status_code}"
    assert "Test MyST Site" in fall_response.text
    
    # Test spring site
    spring_url = f"{JUPYTERHUB_URL}/user/{username}/myst-build/courses/spring/stat159/"
    print(f"Accessing spring site: {spring_url}")
    
    spring_response = None
    for i in range(max_wait):
        try:
            spring_response = session.get(spring_url, timeout=30)
            if spring_response.status_code == 200 and "building" not in spring_response.text.lower():
                break
        except requests.exceptions.Timeout:
            print(f"Timeout on attempt {i+1}, retrying...")
            continue
        except requests.exceptions.RequestException as e:
            print(f"Request exception on attempt {i+1}: {e}")
            continue
        time.sleep(2)
    
    assert spring_response is not None
    assert spring_response.status_code == 200, f"Got status {spring_response.status_code}"
    assert "Spring Semester MyST Site" in spring_response.text
    
    # Verify they are indeed different sites
    assert fall_response.text != spring_response.text
    
    # Clean up
    if courses_dir.exists():
        shutil.rmtree(courses_dir)
