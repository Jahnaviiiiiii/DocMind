import json  #to read and write in json file

def save_chat(query,report):
    with open(    #open the file
        "memory/chat_history.json",   #go to this file in this folder
        "r"                           #read
    ) as file:   
        
        data=json.load(file)  #save in data
    
    data.append(  #add data
        {
            "query":query,
            "report":report
        }
    )

    with open(        #reopen
        "memory/chat_history.json",
        "w"       #now in write mode
    ) as file:
        
        json.dump(data, file, indent=4)   #save
        #indent 4 means 4 spaces at starting for cleaner look