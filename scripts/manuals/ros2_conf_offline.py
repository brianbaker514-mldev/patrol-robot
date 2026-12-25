# --- offline copy for the patrol robot ---
# Added to the end of the original conf.py by build_manuals.sh. No web statistics, no links to online scripts.
extensions = [e for e in extensions if e not in ('sphinx.ext.intersphinx', 'sphinxcontrib.googleanalytics', 'sphinxext.opengraph', 'sphinx_sitemap_ros')]
googleanalytics_enabled = False
project = 'ROS 2 Documentation: Jazzy'
html_theme_options = {'collapse_navigation': True, 'sticky_navigation': True, 'navigation_depth': 3}
html_context = {'display_github': False}
html_logo = 'source/Releases/jazzy-small.png'
html_copy_source = False
html_show_sourcelink = False
macros = {'DISTRO': 'jazzy', 'DISTRO_TITLE': 'Jazzy', 'DISTRO_TITLE_FULL': 'Jazzy Jalisco', 'REPOS_FILE_BRANCH': 'jazzy'}
