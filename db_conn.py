import pymysql
mydb=pymysql.connect(user='root',
                     host='localhost',
                     password='root',
                     port=3306)
print("connection successful",mydb)
