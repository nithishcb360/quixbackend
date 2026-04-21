import psycopg2

def clone_database(master_db_name, tenant_db_name):
    try:
        # Connect to the PostgreSQL server
        conn = psycopg2.connect(dbname='postgres', user='your_user', password='your_password', host='localhost')
        conn.autocommit = True
        cur = conn.cursor()

        # Clone the master database
        cur.execute(f"CREATE DATABASE {tenant_db_name} WITH TEMPLATE {master_db_name} OWNER your_user;")
        print(f"Database {tenant_db_name} created successfully by cloning {master_db_name}.")

        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error cloning database: {e}")

def copy_data(master_db_name, tenant_db_name):
    try:
        # Connect to the master database
        master_conn = psycopg2.connect(dbname=master_db_name, user='your_user', password='your_password', host='localhost')
        master_cur = master_conn.cursor()

        # Connect to the tenant database
        tenant_conn = psycopg2.connect(dbname=tenant_db_name, user='your_user', password='your_password', host='localhost')
        tenant_cur = tenant_conn.cursor()

        # Copy data from master database to tenant database (Tenant table example)
        master_cur.execute("SELECT * FROM public.Tenant;")
        rows = master_cur.fetchall()

        for row in rows:
            tenant_cur.execute(
                "INSERT INTO public.Tenant (name, sub_domain, is_active, logo, contact_no, email, mac_address, ip_address, address, pincode, city, state, country) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                row
            )

        # Close connections
        master_cur.close()
        tenant_cur.close()
        master_conn.close()
        tenant_conn.close()
        
        print(f"Data copied successfully from {master_db_name} to {tenant_db_name}.")
    except Exception as e:
        print(f"Error copying data: {e}")

# Example usage
clone_database('master_db', 'tenant_1')
copy_data('master_db', 'tenant_1')
