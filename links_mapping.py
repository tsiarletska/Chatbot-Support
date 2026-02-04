# links_mapping.py

# Dictionary mapping local filenames to ClickUp URLs
# Keys must match the EXACT filename in your ./data folder (case-sensitive)
CLICKUP_LINKS = {
    # team hub folder
    "about_company.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-63452",
    "about_team.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-64012",
    "feedback.md": "https://app.clickup.com/9002062086/v/dc/8c91486-25332",
    "organisational_structure.md": "https://app.clickup.com/9002062086/docs/8c91486-11232/8c91486-64032",
    # work instructions folder
    "wd_bdm.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60472",
    "rt_bdm.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60632",
    "wd_hr.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60752",
    "rt_hr.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60772",
    "wd_opm.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60692",
    "rt_opm.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60712",
    "wd_pma.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-61512",
    "rt_pma.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-61532",
    "wd_pm.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-21012",
    "rt_pm.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60612",
    "kpi_of_researcher.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-67632",
    "rt_researcher.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60812",
    "wd_researcher.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-60532",
    # employee handbook folder
    "1st_week_plan.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-57912",
    "project_work_methodology.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2104",
    "standby_time.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58812",
    "checklist.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-10532",
    "timekeeping_rules.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-19732",
    "member_salary_rate.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-17892",
    "salary_calculator.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-17892",
    # instruments folder
    "apollo.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2284",
    "apollo_video.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2284",
    "hunter.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2284",
    "hunter_video.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2284",
    "neverbounce.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2284",
    "neverbounce_video.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2284",
    "excel_cleansing.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2184",
    # clokify.md - no link in the file!
    "clokify_video.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-1964",
    "faststone.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2184",
    "bandicam.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2184",
    "mac_screen_recorder.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2184",
    "lightshot.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2184",
    # monosnap.md - no link in the file! - could not found this info in clickup
    "spruler.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2184",
    "linkedin_sales_navigator.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-27092",
    # extenshions/vpn
    "browsec.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "hola.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "urban_vpn_proxy.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "tunnelbear.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    # extensions/english_text
    "grammarly.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "multitran.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "chatgpt.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "google_translate.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "language_tool.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    # extensions/other
    "adblocker.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "ghostery_tracker.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "multiple_url_opener.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "linkclumpplus.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "visited_links_marker.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    "multi_find.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2124",
    # guides folder
    "advanced_google_search.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2264",
    "search_leads.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2224",
    "management_levels.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2244",
    # time management folder
    "tm_file_link.md": "https://docs.google.com/spreadsheets/d/1tdDnaOZeGu0q8tvM06El9ThilIRujQuTKdetVU8H8Aw/edit?gid=1426275246#gid=1426275246",
    "tm_video.md": "https://app.clickup.com/9002062086/hubs/clips/131c5b5a-2518-4fdb-a1e2-c2b8a4a29d76.webm",
    # tm_video.md - no link in the file!
    "time_details.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-67072",
    "tm_rules.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2004",
    # clickup/general folder
    "clickup.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-2204",
    "cu_home.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9832",
    "cu_inbox.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9912",
    "cu_messages_pc.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9712",
    "cu_fav.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9752",
    "cu_task.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9732",
    "cu_subtask.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9772",
    "cu_checklist.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9792",
    "cu_reminder.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9892",
    "cu_assigned_comments.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9872",
    "cu_instructions.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-9852",
    # clickup/chat folder
    "cu_rules.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58552",
    "cu_project_chats.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58512",
    "cu_notifications.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58572",
    "cu_pin.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-59032",
    "cu_search.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-59092",
    "cu_direct.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58532",
    "cu_unread.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58612",
    "cu_replies.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58632",
    "cu_posts.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58912",
    "cu_followups.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58932",
    "cu_drafts.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-59012",
    "cu_activity.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-58992",
    "cu_relationship.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-59052",
    "cu_call.md": "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-59072",
    # faq folder
    "faq_general.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-13312",
    "faq_clockify.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-13312",
    "faq_project.md" : "https://app.clickup.com/9002062086/v/dc/8c91486-11232/8c91486-13312"
}

def get_link_for_file(filename):
    """
    Accepts a filename (e.g., 'HR_Policy.pdf') and returns 
    a clickable HTML link if mapped, otherwise just the name.
    """
    # Clean up filename just in case (strip whitespace)
    clean_name = filename.strip()
    
    if clean_name in CLICKUP_LINKS:
        url = CLICKUP_LINKS[clean_name]
        # Return HTML formatted link
        return f'<a href="{url}">{clean_name}</a>'
    else:
        # If no link exists, just return the plain text name
        return clean_name